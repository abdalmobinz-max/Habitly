"""Integrated Smart-RPC & Habitly Telemetry background QThread worker."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import urllib.request

import psutil
from PySide6.QtCore import QThread, Signal

_ROOT_DIR = Path(__file__).resolve().parent.parent
_RPC_ASSETS_DIR = _ROOT_DIR / "RPC Assets"
if _RPC_ASSETS_DIR.is_dir() and str(_RPC_ASSETS_DIR) not in sys.path:
    sys.path.insert(0, str(_RPC_ASSETS_DIR))

from habitly_desktop.firebase_service import get_app_data_dir
from smartrpc import LEGACY_MUTEX_NAME, MUTEX_NAME
from smartrpc.config import AppConfig
from smartrpc.core import PresenceManager
from smartrpc.habitly_bridge import HabitlyTelemetryBridge
from smartrpc.paths import get_app_data_dir as get_smartrpc_data_dir

_SMARTRPC_DETECT_LOCK = threading.Lock()
_SMARTRPC_DETECT_CACHE: tuple[float, bool] = (0.0, False)


_NO_PROXY_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _check_smartrpc_health_endpoint(bridge_port: int) -> bool:
    try:
        req = urllib.request.Request(
            f"http://127.0.0.1:{int(bridge_port)}/health",
            method="GET",
        )
        with _NO_PROXY_OPENER.open(req, timeout=0.25) as resp:
            if getattr(resp, "status", 200) != 200:
                return False
            data = json.loads(resp.read(2048).decode("utf-8", errors="replace"))
            return isinstance(data, dict) and (data.get("ok") is True or data.get("status") == "ok")
    except Exception:
        return False


def _check_smartrpc_mutex() -> bool:
    try:
        import win32api
        import win32event

        for name in (MUTEX_NAME, LEGACY_MUTEX_NAME):
            try:
                handle = win32event.OpenMutex(0x00100000, False, name)
            except Exception:
                handle = None
            if handle:
                try:
                    win32api.CloseHandle(handle)
                except Exception:
                    pass
                return True
    except Exception:
        pass
    return False


def _check_smartrpc_process() -> bool:
    try:
        my_pid = os.getpid()
        for proc in psutil.process_iter(["pid", "name"]):
            if proc.info.get("pid") == my_pid:
                continue
            low = str(proc.info.get("name") or "").strip().lower()
            if low == "smartrpc.exe" or low.startswith("smartrpc-"):
                return True
    except Exception:
        pass
    return False


def is_standalone_smartrpc_running(bridge_port: int = 6465, *, cache_ttl: float = 2.0) -> bool:
    """Return True whenever standalone SmartRPC.exe (or its /health bridge) is active."""
    global _SMARTRPC_DETECT_CACHE
    now = time.monotonic()
    with _SMARTRPC_DETECT_LOCK:
        cached_at, cached_val = _SMARTRPC_DETECT_CACHE
        if cache_ttl > 0 and (now - cached_at) < cache_ttl:
            return cached_val

    active = (
        _check_smartrpc_mutex()
        or _check_smartrpc_process()
        or _check_smartrpc_health_endpoint(bridge_port)
    )
    with _SMARTRPC_DETECT_LOCK:
        _SMARTRPC_DETECT_CACHE = (time.monotonic(), active)
    return active


def resolve_smartrpc_config_path() -> Path:
    """Return standalone SmartRPC's %APPDATA%\\SmartRPC\\rpc_config.json path."""
    return Path(get_smartrpc_data_dir()) / "rpc_config.json"


def resolve_external_config_path() -> Path:
    """Resolve rpc_config.json externally beside .exe, in SmartRPC AppData, or HabitlyPro AppData."""
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        exe_cfg = exe_dir / "rpc_config.json"
        if exe_cfg.exists() or os.access(exe_dir, os.W_OK):
            return exe_cfg
    else:
        local_cfg = _RPC_ASSETS_DIR / "rpc_config.json"
        if local_cfg.exists():
            return local_cfg
    sr_cfg = resolve_smartrpc_config_path()
    if sr_cfg.exists():
        return sr_cfg
    base = Path(os.environ.get("APPDATA") or Path.home()) / "HabitlyPro"
    try:
        base.mkdir(parents=True, exist_ok=True)
        if os.access(base, os.W_OK):
            return base / "rpc_config.json"
    except OSError:
        pass
    fallback = Path(tempfile.gettempdir()) / "HabitlyPro"
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback / "rpc_config.json"


def resolve_external_sa_path(raw_path: str) -> str:
    clean = (raw_path or "habitly-service-account.json").strip()
    p = Path(clean).expanduser()
    if p.is_absolute():
        return str(p)
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent / p)
    candidates.extend([
        Path(os.environ.get("APPDATA") or Path.home()) / "HabitlyPro" / p,
        Path.cwd() / p,
        _RPC_ASSETS_DIR / p,
    ])
    for cand in candidates:
        try:
            if cand.exists():
                return str(cand.resolve())
        except OSError:
            continue
    return str(candidates[0])


class NativeRpcWorker(QThread):
    """Runs SmartRPC PresenceManager & HabitlyTelemetryBridge in an asyncio QThread."""

    state_updated = Signal(dict)
    habitly_sync_changed = Signal(bool)
    telemetry_flushed = Signal()

    def __init__(self, config: AppConfig, config_path: Path, dry_run: bool = False):
        super().__init__()
        self.config = config
        self.config_path = config_path
        self.dry_run = dry_run
        self._loop: asyncio.AbstractEventLoop | None = None
        self.manager: PresenceManager | None = None
        self._ready = threading.Event()
        self._last_flush_stamp: str | None = None

    def run(self) -> None:
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)

        history_path = str(get_app_data_dir() / "telemetry_history.json")
        bridge = HabitlyTelemetryBridge(
            uid=self.config.habitly_uid,
            service_account_path=resolve_external_sa_path(self.config.habitly_service_account_path),
            flush_interval=self.config.habitly_flush_interval,
            sync_poll_interval=self.config.habitly_sync_poll_interval,
            history_file=history_path,
        )

        self.manager = PresenceManager(
            config=self.config,
            dry_run=self.dry_run,
            once=False,
            enable_browser_bridge=False,
            yield_discord_ipc_when=lambda: is_standalone_smartrpc_running(
                getattr(self.config, "browser_bridge_port", 6465)
            ),
            on_state=self._handle_state,
            on_habitly_sync_changed=self.habitly_sync_changed.emit,
            habitly_bridge=bridge,
        )
        self._ready.set()
        try:
            self._loop.run_until_complete(self.manager.run())
        finally:
            self._loop.close()

    def _handle_state(self, state: dict) -> None:
        hab = state.get("habitly_status") or {}
        flush_stamp = hab.get("last_flush")
        if flush_stamp and flush_stamp != self._last_flush_stamp:
            self._last_flush_stamp = flush_stamp
            self.telemetry_flushed.emit()
        self.state_updated.emit(state)

    def get_live_snapshot(self) -> dict:
        if self.manager and self.manager.habitly_bridge:
            return self.manager.habitly_bridge.get_daily_snapshot()
        return {
            "gamingMinutes": 0.0,
            "focusMinutes": 0.0,
            "otherMinutes": 0.0,
            "apps": {},
            "appCategories": {},
            "logs": [],
        }

    def get_all_history_snapshots(self) -> dict:
        if self.manager and self.manager.habitly_bridge:
            return self.manager.habitly_bridge.get_all_history_snapshots()
        return {}

    def refresh(self) -> None:
        if self._ready.is_set() and self._loop and self.manager and not self._loop.is_closed():
            resolved_sa = resolve_external_sa_path(self.config.habitly_service_account_path)

            def _do_refresh() -> None:
                self.manager.habitly_bridge.reconfigure(
                    uid=self.config.habitly_uid,
                    service_account_path=resolved_sa,
                    flush_interval=self.config.habitly_flush_interval,
                    sync_poll_interval=self.config.habitly_sync_poll_interval,
                )
                self.manager.trigger_refresh()

            try:
                self._loop.call_soon_threadsafe(_do_refresh)
            except RuntimeError:
                pass

    def push_habitly_sync(self, enabled: bool) -> None:
        if self._ready.is_set() and self._loop and self.manager and not self._loop.is_closed():
            try:
                self._loop.call_soon_threadsafe(self.manager.push_habitly_sync_state, bool(enabled))
            except RuntimeError:
                pass

    def flush_now(self) -> None:
        if self._ready.is_set() and self._loop and self.manager and not self._loop.is_closed():
            try:
                self._loop.call_soon_threadsafe(self.manager.flush_habitly_now)
            except RuntimeError:
                pass

    def stop(self) -> None:
        if self._ready.is_set() and self._loop and self.manager and not self._loop.is_closed():
            try:
                self._loop.call_soon_threadsafe(self.manager.request_stop)
            except RuntimeError:
                pass
        self.wait(6000)
