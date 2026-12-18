"""Native Firebase Auth/Firestore sync and offline JSON cache for Habitly Pro."""

from __future__ import annotations

import base64
from datetime import datetime, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import logging
import os
from pathlib import Path
import secrets
import sys
import tempfile
import threading
import time
from typing import Any
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

from habitly_desktop import APP_TITLE
from habitly_desktop.store import create_default_state, normalize_state

_ROOT_DIR = Path(__file__).resolve().parent.parent
_RPC_ASSETS_DIR = _ROOT_DIR / "RPC Assets"
if _RPC_ASSETS_DIR.is_dir() and str(_RPC_ASSETS_DIR) not in sys.path:
    sys.path.insert(0, str(_RPC_ASSETS_DIR))

from smartrpc.habitly_auth import (
    clear_shared_session,
    get_session_mtime,
    get_shared_session_path,
    load_shared_session,
    refresh_session_token,
    save_shared_session,
    sign_in_with_google as _shared_google_signin,
)
from smartrpc.habitly_bridge import HabitlyTelemetryBridge

logger = logging.getLogger(APP_TITLE)

# Public Firebase Web API key & Project ID matching src/config/firebase.js
DEFAULT_WEB_API_KEY = "AIzaSyA3EJO54Yt-Umf2DOg1CpaqHba1zyafIOY"
DEFAULT_PROJECT_ID = "habitly-5c746"


def get_app_data_dir() -> Path:
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        try:
            if (exe_dir / "portable.flag").exists():
                return exe_dir
        except OSError:
            pass
    base = Path(os.environ.get("APPDATA") or Path.home())
    target = base / "HabitlyPro"
    try:
        target.mkdir(parents=True, exist_ok=True)
        return target
    except OSError:
        fallback = Path(tempfile.gettempdir()) / "HabitlyPro"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def _atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".habitly_", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def _to_fs_value(val: Any) -> dict[str, Any]:
    if val is None:
        return {"nullValue": None}
    if isinstance(val, bool):
        return {"booleanValue": val}
    if isinstance(val, int):
        return {"integerValue": str(val)}
    if isinstance(val, float):
        return {"doubleValue": val}
    if isinstance(val, str):
        return {"stringValue": val}
    if isinstance(val, list):
        return {"arrayValue": {"values": [_to_fs_value(v) for v in val]}}
    if isinstance(val, dict):
        return {"mapValue": {"fields": {str(k): _to_fs_value(v) for k, v in val.items()}}}
    return {"stringValue": str(val)}


def _from_fs_value(val: dict[str, Any]) -> Any:
    if not isinstance(val, dict):
        return None
    if "nullValue" in val:
        return None
    if "booleanValue" in val:
        return bool(val["booleanValue"])
    if "integerValue" in val:
        return int(val["integerValue"])
    if "doubleValue" in val:
        return float(val["doubleValue"])
    if "stringValue" in val:
        return str(val["stringValue"])
    if "timestampValue" in val:
        return str(val["timestampValue"])
    if "arrayValue" in val:
        return [_from_fs_value(x) for x in val["arrayValue"].get("values", [])]
    if "mapValue" in val:
        return {k: _from_fs_value(v) for k, v in val["mapValue"].get("fields", {}).items()}
    return None


def _from_fs_fields(fields: dict[str, Any]) -> dict[str, Any]:
    return {k: _from_fs_value(v) for k, v in (fields or {}).items()}


class FirebaseNativeService:
    """Handles native Firebase session persistence, local offline cache, and Firestore REST/SA sync."""

    def __init__(
        self,
        api_key: str = DEFAULT_WEB_API_KEY,
        project_id: str = DEFAULT_PROJECT_ID,
    ) -> None:
        self.api_key = api_key
        self.project_id = project_id
        self.data_dir = get_app_data_dir()
        self.session_path = Path(get_shared_session_path())
        self.cache_path = self.data_dir / "habitly_cache.json"
        self.oauth_path = self.data_dir / "oauth_config.json"
        self._lock = threading.Lock()
        self.session: dict[str, Any] = self._load_session()
        self.oauth_config: dict[str, str] = self._load_oauth_config()
        self._sa_bridge: HabitlyTelemetryBridge | None = None

    def _load_oauth_config(self) -> dict[str, str]:
        candidates = [self.oauth_path]
        if getattr(sys, "frozen", False):
            candidates.insert(0, Path(sys.executable).resolve().parent / "oauth_config.json")
        else:
            candidates.insert(0, _ROOT_DIR / "oauth_config.json")
        for cand in candidates:
            try:
                if cand.exists():
                    with open(cand, "r", encoding="utf-8") as f:
                        raw = json.load(f)
                    if isinstance(raw, dict):
                        return {
                            "client_id": str(raw.get("client_id") or "").strip(),
                            "client_secret": str(raw.get("client_secret") or "").strip(),
                        }
            except Exception:
                pass
        return {"client_id": "", "client_secret": ""}

    def save_oauth_config(self, client_id: str, client_secret: str = "") -> None:
        self.oauth_config = {
            "client_id": client_id.strip(),
            "client_secret": client_secret.strip(),
        }
        try:
            _atomic_write_json(self.oauth_path, self.oauth_config)
        except Exception as exc:
            logger.warning("Could not save oauth_config.json: %s", exc)

    def configure_service_account(self, uid: str, sa_path: str) -> None:
        clean_uid = (uid or "").strip()
        if not clean_uid or not sa_path or not os.path.exists(sa_path):
            self._sa_bridge = None
            return
        self._sa_bridge = HabitlyTelemetryBridge(uid=clean_uid, service_account_path=sa_path)
        if not self._sa_bridge.is_configured:
            self._sa_bridge = None

    # ------------------------------------------------------------------ Local Cache & Session
    def _load_session(self) -> dict[str, Any]:
        return load_shared_session()

    def reload_shared_session(self) -> tuple[bool, str, str]:
        """Reload shared Google session if updated externally (e.g. by SmartRPC)."""
        old_uid = self.uid
        old_tok = str(self.session.get("refreshToken") or self.session.get("idToken") or "")
        fresh = load_shared_session()
        new_uid = str(fresh.get("uid") or "").strip()
        new_tok = str(fresh.get("refreshToken") or fresh.get("idToken") or "")
        if not fresh and self.session.get("authMode") == "service_account":
            return False, old_uid, old_uid
        changed = (new_uid != old_uid) or (new_tok != old_tok)
        self.session = fresh
        return changed, old_uid, new_uid

    def save_session(self, session_data: dict[str, Any]) -> None:
        self.session = save_shared_session(session_data)

    def clear_session(self) -> None:
        self.session = {}
        clear_shared_session()

    def load_local_cache(self) -> dict[str, Any]:
        try:
            if self.cache_path.exists():
                with open(self.cache_path, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                if isinstance(raw, dict):
                    return {
                        "state": normalize_state(raw.get("state")),
                        "telemetryByDate": raw.get("telemetryByDate") or {},
                    }
        except Exception:
            pass
        return {"state": create_default_state(), "telemetryByDate": {}}

    def save_local_cache(self, state: dict[str, Any], telemetry_by_date: dict[str, Any]) -> None:
        try:
            _atomic_write_json(
                self.cache_path,
                {"state": state, "telemetryByDate": telemetry_by_date},
            )
        except Exception as exc:
            logger.debug("Could not write local cache: %s", exc)

    @property
    def uid(self) -> str:
        return str(self.session.get("uid") or "").strip()

    @property
    def display_name(self) -> str:
        return str(self.session.get("displayName") or self.session.get("email") or "Habitly user")

    @property
    def is_cloud_signed_in(self) -> bool:
        return bool(self.uid and (self.session.get("idToken") or self.session.get("refreshToken") or self._sa_bridge))

    # ------------------------------------------------------------------ Native Firebase Auth (REST)
    def _http_json(self, method: str, url: str, payload: dict[str, Any] | None = None, headers: dict[str, str] | None = None) -> dict[str, Any]:
        raw = json.dumps(payload).encode("utf-8") if payload is not None else None
        req_headers = dict(headers or {})
        if raw is not None and "Content-Type" not in req_headers:
            req_headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=raw, headers=req_headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                text = resp.read().decode("utf-8")
                return json.loads(text) if text else {}
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            if exc.code == 404:
                return {}
            try:
                err_json = json.loads(body)
                msg = err_json.get("error", {}).get("message") or body[:200]
            except Exception:
                msg = body[:200]
            raise RuntimeError(f"Firebase HTTP {exc.code}: {msg}") from exc

    def connect_with_uid(self, uid: str, display_name: str = "Habitly user") -> dict[str, Any]:
        session = {
            "uid": uid.strip(),
            "email": "",
            "displayName": display_name.strip() or "Habitly user",
            "authMode": "service_account",
        }
        self.save_session(session)
        return session

    def sign_in_with_google(
        self,
        client_id: str | None = None,
        client_secret: str | None = None,
        timeout_sec: int = 120,
    ) -> dict[str, Any]:
        """Run shared Google OAuth flow and persist common ecosystem session."""
        cid = (client_id if client_id is not None else self.oauth_config.get("client_id", "")).strip()
        csec = (client_secret if client_secret is not None else self.oauth_config.get("client_secret", "")).strip()
        session = _shared_google_signin(
            api_key=self.api_key,
            project_id=self.project_id,
            client_id=cid,
            client_secret=csec,
            app_label="Habitly Ecosystem",
            timeout_sec=timeout_sec,
        )
        self.session = session
        return session

    def _get_auth_token(self) -> str | None:
        if self._sa_bridge and self._sa_bridge.is_configured:
            try:
                return self._sa_bridge._get_rest_token()
            except Exception:
                pass
        if not self.session:
            return None
        try:
            tok = refresh_session_token(self.session, api_key=self.api_key)
            self.session = load_shared_session() or self.session
            return tok
        except Exception:
            id_tok = self.session.get("idToken")
            return str(id_tok) if id_tok else None

    def _active_project_id(self) -> str:
        if self._sa_bridge and self._sa_bridge._project_id:
            return self._sa_bridge._project_id
        return self.project_id

    def _doc_url(self, *segments: str) -> str:
        proj = self._active_project_id()
        quoted = "/".join(urllib.parse.quote(s, safe="") for s in segments)
        return f"https://firestore.googleapis.com/v1/projects/{proj}/databases/(default)/documents/{quoted}"

    # ------------------------------------------------------------------ Cloud Operations
    def load_user_state(self) -> dict[str, Any] | None:
        if not self.uid:
            return None
        token = self._get_auth_token()
        if not token:
            return None
        doc = self._http_json("GET", self._doc_url("users", self.uid), headers={"Authorization": f"Bearer {token}"})
        if not doc or "fields" not in doc:
            return None
        state = normalize_state(_from_fs_fields(doc["fields"]))
        # Merge immutable cloud-side dayLocks subcollection
        try:
            locks_resp = self._http_json(
                "GET",
                f"{self._doc_url('users', self.uid, 'dayLocks')}?pageSize=200",
                headers={"Authorization": f"Bearer {token}"},
            )
            for lock_doc in locks_resp.get("documents", []) or []:
                name_parts = str(lock_doc.get("name") or "").split("/")
                d_key = name_parts[-1] if name_parts else ""
                fields = _from_fs_fields(lock_doc.get("fields", {}))
                if d_key and len(d_key) == 10 and isinstance(fields, dict):
                    state.setdefault("lockedDays", {})[d_key] = {
                        "date": d_key,
                        "lockedAt": str(fields.get("lockedAt") or ""),
                        "done": max(0, int(fields.get("done") or 0)),
                        "total": max(0, int(fields.get("total") or 0)),
                        "remaining": max(0, int(fields.get("remaining") or 0)),
                        "habitsDone": [str(x) for x in (fields.get("habitsDone") or [])],
                        "autoLocked": bool(fields.get("autoLocked")),
                    }
        except Exception:
            pass
        return state

    def save_user_state(self, state: dict[str, Any]) -> bool:
        if not self.uid:
            return False
        token = self._get_auth_token()
        if not token:
            return False
        now_iso = datetime.now(timezone.utc).isoformat()
        state["lastSaved"] = now_iso
        fields = {
            "profile": _to_fs_value(
                {
                    "uid": self.uid,
                    "displayName": self.display_name,
                    "email": self.session.get("email", ""),
                }
            ),
            "habits": _to_fs_value(state.get("habits", [])),
            "habitConfigs": _to_fs_value(state.get("habitConfigs", [])),
            "data": _to_fs_value(state.get("data", {})),
            "lockedDays": _to_fs_value(state.get("lockedDays", {})),
            "settings": _to_fs_value(state.get("settings", {"rpcSyncEnabled": True})),
            "lastSaved": _to_fs_value(now_iso),
            "updatedAt": {"timestampValue": now_iso},
        }
        masks = "&".join(
            f"updateMask.fieldPaths={k}"
            for k in ("profile", "habits", "habitConfigs", "data", "lockedDays", "settings", "lastSaved", "updatedAt")
        )
        url = f"{self._doc_url('users', self.uid)}?{masks}"
        self._http_json("PATCH", url, {"fields": fields}, headers={"Authorization": f"Bearer {token}"})
        return True

    def create_cloud_day_lock(self, lock_record: dict[str, Any]) -> bool:
        if not self.uid or not isinstance(lock_record, dict):
            return False
        d_key = str(lock_record.get("date") or "").strip()
        if not d_key:
            return False
        token = self._get_auth_token()
        if not token:
            return False
        try:
            existing = self._http_json(
                "GET",
                self._doc_url("users", self.uid, "dayLocks", d_key),
                headers={"Authorization": f"Bearer {token}"},
            )
            if existing and "fields" in existing:
                return True
            fields = {
                "date": _to_fs_value(d_key),
                "lockedAt": _to_fs_value(str(lock_record.get("lockedAt") or datetime.now(timezone.utc).isoformat())),
                "done": _to_fs_value(max(0, int(lock_record.get("done") or 0))),
                "total": _to_fs_value(max(0, int(lock_record.get("total") or 0))),
                "remaining": _to_fs_value(max(0, int(lock_record.get("remaining") or 0))),
                "habitsDone": _to_fs_value([str(x) for x in (lock_record.get("habitsDone") or [])]),
                "autoLocked": _to_fs_value(bool(lock_record.get("autoLocked"))),
            }
            url = f"{self._doc_url('users', self.uid, 'dayLocks')}?documentId={urllib.parse.quote(d_key)}"
            self._http_json("POST", url, {"fields": fields}, headers={"Authorization": f"Bearer {token}"})
            return True
        except Exception as exc:
            logger.debug("create_cloud_day_lock warning: %s", exc)
            return False

    def push_rpc_sync_setting(self, enabled: bool) -> bool:
        if not self.uid:
            return False
        token = self._get_auth_token()
        if not token:
            return False
        url = f"{self._doc_url('users', self.uid)}?updateMask.fieldPaths=settings.rpcSyncEnabled"
        self._http_json(
            "PATCH",
            url,
            {"fields": {"settings": _to_fs_value({"rpcSyncEnabled": bool(enabled)})}},
            headers={"Authorization": f"Bearer {token}"},
        )
        # Also mirror status onto today's telemetry doc so listeners flip immediately
        try:
            today_key = datetime.now().strftime("%Y-%m-%d")
            now_iso = datetime.now(timezone.utc).isoformat()
            tel_url = (
                f"{self._doc_url('users', self.uid, 'telemetry', today_key)}"
                "?updateMask.fieldPaths=status&updateMask.fieldPaths=source&updateMask.fieldPaths=updatedAt"
            )
            self._http_json(
                "PATCH",
                tel_url,
                {
                    "fields": {
                        "status": _to_fs_value("online" if enabled else "paused"),
                        "source": _to_fs_value("smart-rpc"),
                        "updatedAt": {"timestampValue": now_iso},
                    }
                },
                headers={"Authorization": f"Bearer {token}"},
            )
        except Exception:
            pass
        return True

    def load_telemetry(self, date_str: str) -> dict[str, Any] | None:
        if not self.uid:
            return None
        token = self._get_auth_token()
        if not token:
            return None
        doc = self._http_json(
            "GET",
            self._doc_url("users", self.uid, "telemetry", date_str),
            headers={"Authorization": f"Bearer {token}"},
        )
        if not doc or "fields" not in doc:
            return None
        data = _from_fs_fields(doc["fields"])
        return {
            "gamingMinutes": float(data.get("gamingMinutes") or 0.0),
            "focusMinutes": float(data.get("focusMinutes") or 0.0),
            "otherMinutes": float(data.get("otherMinutes") or 0.0),
            "apps": {str(k): float(v) for k, v in (data.get("apps") or {}).items()} if isinstance(data.get("apps"), dict) else {},
            "appCategories": dict(data.get("appCategories") or {}) if isinstance(data.get("appCategories"), dict) else {},
            "logs": list(data.get("logs") or []) if isinstance(data.get("logs"), list) else [],
            "source": str(data.get("source") or "smart-rpc"),
            "status": str(data.get("status") or ""),
        }

    def save_telemetry_snapshot(self, date_str: str, tel: dict[str, Any], status: str = "online") -> bool:
        """Persist whole-day telemetry directly to Firestore via user's auth token."""
        if not self.uid or not tel:
            return False
        token = self._get_auth_token()
        if not token:
            return False
        now_iso = datetime.now(timezone.utc).isoformat()
        logs_trimmed = (tel.get("logs") or [])[-80:]
        fields = {
            "gamingMinutes": _to_fs_value(float(tel.get("gamingMinutes") or 0.0)),
            "focusMinutes": _to_fs_value(float(tel.get("focusMinutes") or 0.0)),
            "otherMinutes": _to_fs_value(float(tel.get("otherMinutes") or 0.0)),
            "apps": _to_fs_value(tel.get("apps") or {}),
            "appCategories": _to_fs_value(tel.get("appCategories") or {}),
            "logs": _to_fs_value(logs_trimmed),
            "source": _to_fs_value("smart-rpc"),
            "status": _to_fs_value(status if status in {"online", "paused", "offline"} else "online"),
            "updatedAt": {"timestampValue": now_iso},
        }
        masks = "&".join(
            f"updateMask.fieldPaths={k}"
            for k in ("gamingMinutes", "focusMinutes", "otherMinutes", "apps", "appCategories", "logs", "source", "status", "updatedAt")
        )
        url = f"{self._doc_url('users', self.uid, 'telemetry', date_str)}?{masks}"
        self._http_json("PATCH", url, {"fields": fields}, headers={"Authorization": f"Bearer {token}"})
        return True
