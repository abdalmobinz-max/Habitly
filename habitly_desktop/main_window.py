"""Main native PySide6 Window for Habitly Pro."""

from __future__ import annotations

from datetime import date, datetime
import os
from pathlib import Path
import sys
import threading

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from habitly_desktop import APP_TITLE, APP_VERSION, SHOW_EVENT_NAME
from habitly_desktop.firebase_service import FirebaseNativeService
from smartrpc.habitly_auth import get_session_mtime
from habitly_desktop.rpc_worker import (
    NativeRpcWorker,
    resolve_external_config_path,
    resolve_external_sa_path,
    resolve_smartrpc_config_path,
)
from habitly_desktop.store import HabitlyStore, create_default_state
from habitly_desktop.theme import HABITLY_QSS
from habitly_desktop.tray import HabitlyTray
from habitly_desktop.views.dashboard_view import DashboardView
from habitly_desktop.views.history_view import HistoryView
from habitly_desktop.views.settings_view import SettingsView
from habitly_desktop.views.tracker_view import TrackerView

_ROOT_DIR = Path(__file__).resolve().parent.parent
_RPC_ASSETS_DIR = _ROOT_DIR / "RPC Assets"
if _RPC_ASSETS_DIR.is_dir() and str(_RPC_ASSETS_DIR) not in sys.path:
    sys.path.insert(0, str(_RPC_ASSETS_DIR))

from smartrpc.config import AppConfig


def resolve_habitly_icon() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base = Path(sys._MEIPASS)
    else:
        base = _ROOT_DIR
    ico = base / "assets" / "habitly.ico"
    return ico if ico.exists() else (base / "assets" / "habitly.png")


class ShowWindowWatcher(QThread):
    """Restores existing native window when a second instance launches."""

    show_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._stop = False
        self._evt = None

    def run(self) -> None:
        try:
            import win32api
            import win32event

            self._evt = win32event.CreateEvent(None, False, False, SHOW_EVENT_NAME)
        except Exception:
            return
        try:
            while not self._stop:
                rc = win32event.WaitForSingleObject(self._evt, 500)
                if rc == win32event.WAIT_OBJECT_0 and not self._stop:
                    self.show_requested.emit()
        finally:
            if self._evt is not None:
                try:
                    import win32api

                    win32api.CloseHandle(self._evt)
                except Exception:
                    pass

    def stop(self) -> None:
        self._stop = True
        if self._evt is not None:
            try:
                import win32event

                win32event.SetEvent(self._evt)
            except Exception:
                pass
        self.wait(1500)


class CloudTaskThread(QThread):
    """Runs blocking Firebase REST/SDK calls off the Qt UI thread."""

    loaded = Signal(object, object)  # cloud_state, today_telemetry
    history_telemetry_loaded = Signal(str, object)
    saved = Signal(bool, str)
    google_signed_in = Signal(object, str)  # session_dict | None, error_msg

    def __init__(self, svc: FirebaseNativeService, mode: str, payload=None):
        super().__init__()
        self.svc = svc
        self.mode = mode
        self.payload = payload

    def run(self) -> None:
        if self.mode == "load_all":
            cloud_state = None
            today_tel = None
            try:
                cloud_state = self.svc.load_user_state()
            except Exception:
                cloud_state = None
            try:
                today_tel = self.svc.load_telemetry(HabitlyStore.today_date_key())
            except Exception:
                today_tel = None
            self.loaded.emit(cloud_state, today_tel)
        elif self.mode == "save_state":
            state_payload, tel_date, tel_payload = self.payload
            try:
                ok = self.svc.save_user_state(state_payload)
                if tel_payload:
                    try:
                        self.svc.save_telemetry_snapshot(tel_date, tel_payload)
                    except Exception:
                        pass
                self.saved.emit(ok, "All changes synced" if ok else "Offline cache saved")
            except Exception as exc:
                self.saved.emit(False, f"Offline cache saved ({exc})")
        elif self.mode == "lock_day":
            state_payload, lock_records = self.payload
            try:
                ok = True
                for rec in (lock_records or []):
                    if not self.svc.create_cloud_day_lock(rec):
                        ok = False
                if not self.svc.save_user_state(state_payload):
                    ok = False
                self.saved.emit(ok, "Day locked in cloud" if ok else "Locked offline (sync pending)")
            except Exception as exc:
                self.saved.emit(False, f"Locked locally ({exc})")
        elif self.mode == "save_telemetry":
            tel_date, tel_payload = self.payload
            try:
                if tel_payload:
                    self.svc.save_telemetry_snapshot(tel_date, tel_payload)
            except Exception:
                pass
        elif self.mode == "load_telemetry":
            date_str = str(self.payload)
            try:
                tel = self.svc.load_telemetry(date_str)
            except Exception:
                tel = None
            self.history_telemetry_loaded.emit(date_str, tel)
        elif self.mode == "push_sync":
            try:
                self.svc.push_rpc_sync_setting(bool(self.payload))
            except Exception:
                pass
        elif self.mode == "google_signin":
            cid, csec = self.payload
            try:
                sess = self.svc.sign_in_with_google(cid, csec)
                self.google_signed_in.emit(sess, "")
            except Exception as exc:
                self.google_signed_in.emit(None, str(exc))


class HabitlyMainWindow(QMainWindow):
    """Pure native PySide6 desktop window + tray + Smart-RPC daemon."""

    def __init__(self, dry_run: bool = False, start_minimized: bool = False):
        super().__init__()
        self.dry_run = dry_run
        self._quitting = False
        self._tray_hint_shown = False
        self._active_tasks: list[CloudTaskThread] = []

        self.config_path = resolve_external_config_path()
        self.smartrpc_config_path = resolve_smartrpc_config_path()
        self.config = AppConfig.load(str(self.config_path))
        self._config_mtime = self._read_config_mtime(self.config_path)
        self._smartrpc_config_mtime = self._read_config_mtime(self.smartrpc_config_path)
        self._session_mtime = get_session_mtime()
        # If standalone SmartRPC config is newer on startup, adopt its toggle states
        if (
            self.smartrpc_config_path.exists()
            and self.smartrpc_config_path.resolve() != self.config_path.resolve()
            and self._smartrpc_config_mtime > self._config_mtime
        ):
            sr_cfg = AppConfig.load(str(self.smartrpc_config_path))
            self.config.habitly_telemetry_enabled = sr_cfg.habitly_telemetry_enabled
            self.config.discord_rpc_enabled = sr_cfg.discord_rpc_enabled
            self.config.sync_remote_setting = sr_cfg.sync_remote_setting
            self.config.save(str(self.config_path))
            self._config_mtime = self._read_config_mtime(self.config_path)
        self._autosave_ticks = 0

        self.firebase_svc = FirebaseNativeService()
        uid = self.firebase_svc.uid or self.config.habitly_uid
        sa_path = resolve_external_sa_path(self.config.habitly_service_account_path)
        if uid and os.path.exists(sa_path):
            self.firebase_svc.configure_service_account(uid, sa_path)
            if not self.firebase_svc.uid:
                self.firebase_svc.connect_with_uid(uid)
        elif self.firebase_svc.uid:
            if not self.config.habitly_uid:
                self.config.habitly_uid = self.firebase_svc.uid
                self.config.save(str(self.config_path))
            self._mirror_toggles_to_smartrpc_config()

        # Instant offline cache load (<1s startup)
        self.store = HabitlyStore()
        cached = self.firebase_svc.load_local_cache()
        self.store.state = cached["state"]
        self._last_active_date = HabitlyStore.today_date_key()
        self.store.auto_lock_expired_days()
        self.store.telemetry_by_date = cached.get("telemetryByDate") or {}
        self.store.today_telemetry = self.store.telemetry_by_date.get(self._last_active_date)

        self._icon = QIcon(str(resolve_habitly_icon()))
        self.setWindowTitle(APP_TITLE)
        self.setWindowIcon(self._icon)
        self.resize(1360, 860)
        self.setMinimumSize(960, 640)
        self.setStyleSheet(HABITLY_QSS)

        self._build_ui()
        self._setup_tray()

        self.rpc_worker = NativeRpcWorker(self.config, self.config_path, dry_run=self.dry_run)
        self.rpc_worker.state_updated.connect(self._on_rpc_state)
        self.rpc_worker.habitly_sync_changed.connect(self._on_remote_habitly_sync)
        self.rpc_worker.telemetry_flushed.connect(self._on_telemetry_flushed)
        self.rpc_worker.start()

        # Keep local SmartRPC settings aligned with startup config before cloud refresh
        if not self.config.habitly_telemetry_enabled:
            self.store.state.setdefault("settings", {})["rpcSyncEnabled"] = False

        # Merge any locally persisted SmartRPC multi-day telemetry immediately
        local_history = self.rpc_worker.get_all_history_snapshots()
        for ds, snap in local_history.items():
            self._merge_day_telemetry(ds, snap)
        self.store.today_telemetry = self.store.telemetry_by_date.get(HabitlyStore.today_date_key())
        if self.store.today_telemetry is not None and not self.config.habitly_telemetry_enabled:
            self.store.today_telemetry["status"] = "paused"

        self.show_watcher = ShowWindowWatcher()
        self.show_watcher.show_requested.connect(self.bring_to_front)
        self.show_watcher.start()

        # 15-second autosave timer
        self._autosave_timer = QTimer(self)
        self._autosave_timer.timeout.connect(self._autosave_tick)
        self._autosave_timer.start(15000)

        self._refresh_all()
        if self.firebase_svc.is_cloud_signed_in:
            self._trigger_cloud_load()

        if start_minimized:
            QTimer.singleShot(0, self.hide)

    # ------------------------------------------------------------------ UI Construction
    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("MainSurface")
        self.setCentralWidget(root)

        shell = QHBoxLayout(root)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        # Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(236)
        sbl = QVBoxLayout(sidebar)
        sbl.setContentsMargins(16, 24, 16, 18)
        sbl.setSpacing(6)

        brand = QHBoxLayout()
        mark = QLabel("✓")
        mark.setObjectName("LogoMark")
        mark.setFixedSize(34, 34)
        mark.setAlignment(Qt.AlignCenter)
        brand_lbl = QLabel("habitly")
        brand_lbl.setObjectName("LogoText")
        brand.addWidget(mark)
        brand.addSpacing(8)
        brand.addWidget(brand_lbl)
        brand.addStretch()
        sbl.addLayout(brand)
        sbl.addSpacing(22)

        ws_lbl = QLabel("WORKSPACE")
        ws_lbl.setObjectName("NavSection")
        sbl.addWidget(ws_lbl)

        self._nav_btns: list[QPushButton] = []
        nav_items = (
            ("Dashboard", "▦"),
            ("History", "◷"),
            ("Habit tracker", "✓"),
            ("Settings", "⚙"),
        )
        for idx, (label, icon_ch) in enumerate(nav_items):
            if idx == 3:
                sbl.addSpacing(10)
                mg_lbl = QLabel("MANAGE")
                mg_lbl.setObjectName("NavSection")
                sbl.addWidget(mg_lbl)
            btn = QPushButton(f"  {icon_ch}   {label}")
            btn.setObjectName("NavBtn")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _=False, i=idx: self._switch_page(i))
            sbl.addWidget(btn)
            self._nav_btns.append(btn)

        sbl.addStretch()

        foot = QFrame()
        foot.setObjectName("SideFoot")
        fl = QVBoxLayout(foot)
        fl.setContentsMargins(14, 14, 14, 14)
        fl.setSpacing(6)
        ft = QLabel("Automatic saving")
        ft.setStyleSheet("color: #ffffff; font-size: 13px; font-weight: 700;")
        fp = QLabel("Saved every 15s locally & synced with Firestore.")
        fp.setStyleSheet("color: #a8bbb0; font-size: 11px;")
        fp.setWordWrap(True)
        self._side_save_lbl = QLabel("● Ready")
        self._side_save_lbl.setStyleSheet("color: #9fe3b7; font-size: 11px; font-weight: 600;")
        fl.addWidget(ft)
        fl.addWidget(fp)
        fl.addWidget(self._side_save_lbl)
        sbl.addWidget(foot)
        shell.addWidget(sidebar)

        # Right Main Content
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(32, 22, 28, 12)
        rl.setSpacing(16)

        top = QHBoxLayout()
        greet_col = QVBoxLayout()
        greet_col.setSpacing(2)
        self._date_lbl = QLabel("")
        self._date_lbl.setObjectName("Eyebrow")
        self._greeting_lbl = QLabel("")
        self._greeting_lbl.setObjectName("PageTitle")
        greet_col.addWidget(self._date_lbl)
        greet_col.addWidget(self._greeting_lbl)
        top.addLayout(greet_col, stretch=1)

        self._save_pill = QLabel("● Local cache ready")
        self._save_pill.setObjectName("SavePill")
        self._auth_btn = QPushButton("Sign in")
        self._auth_btn.setObjectName("SecondaryBtn")
        self._auth_btn.setCursor(Qt.PointingHandCursor)
        self._auth_btn.clicked.connect(self._open_signin_dialog)
        self._user_lbl = QLabel("Habitly user")
        self._user_lbl.setStyleSheet("font-size: 12px; font-weight: 700; color: #415148;")
        self._avatar_lbl = QLabel("H")
        self._avatar_lbl.setObjectName("AvatarPill")
        self._avatar_lbl.setFixedSize(38, 38)
        self._avatar_lbl.setAlignment(Qt.AlignCenter)

        top.addWidget(self._save_pill)
        top.addSpacing(8)
        top.addWidget(self._auth_btn)
        top.addWidget(self._user_lbl)
        top.addWidget(self._avatar_lbl)
        rl.addLayout(top)

        self._pages = QStackedWidget()
        self.dashboard_view = DashboardView(self.store)
        self.history_view = HistoryView(self.store)
        self.tracker_view = TrackerView(self.store)
        self.settings_view = SettingsView(self.store, self.config, self.firebase_svc)

        self.dashboard_view.habit_toggled.connect(self._on_today_habit_toggled)
        self.dashboard_view.history_day_clicked.connect(self._on_history_day_selected)
        self.dashboard_view.lock_day_requested.connect(self._on_lock_day_clicked)
        self.history_view.date_requested.connect(self._on_history_tab_date_requested)
        self.tracker_view.cell_toggled.connect(self._on_tracker_cell_toggled)
        self.tracker_view.period_changed.connect(self._on_period_changed)

        self.settings_view.habits_changed.connect(self._on_habits_edited)
        self.settings_view.toggles_changed.connect(self._on_toggles_changed)
        self.settings_view.rpc_settings_saved.connect(self._on_rpc_settings_saved)
        self.settings_view.flush_requested.connect(lambda: self.rpc_worker.flush_now())
        self.settings_view.auth_google_requested.connect(lambda: self._on_auth_google())
        self.settings_view.auth_logout_requested.connect(self._on_auth_logout)
        self.settings_view.backup_restored.connect(self._on_backup_or_reset)
        self.settings_view.data_reset.connect(self._on_data_reset)

        self._pages.addWidget(self.dashboard_view)
        self._pages.addWidget(self.history_view)
        self._pages.addWidget(self.tracker_view)
        self._pages.addWidget(self.settings_view)
        rl.addWidget(self._pages, stretch=1)
        shell.addWidget(right, stretch=1)

        self._switch_page(0)

    def _setup_tray(self) -> None:
        self.tray = HabitlyTray(self._icon, self)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.open_act.triggered.connect(self.bring_to_front)
        self.tray.discord_act.toggled.connect(self._on_tray_discord)
        self.tray.habitly_act.toggled.connect(self._on_tray_habitly)
        self.tray.quit_act.triggered.connect(self.quit_app)
        self.tray.show()

    def _switch_page(self, index: int) -> None:
        self._pages.setCurrentIndex(index)
        for i, btn in enumerate(self._nav_btns):
            btn.setProperty("active", "true" if i == index else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        if index == 0:
            self.dashboard_view.refresh(getattr(self, "_latest_rpc_state", None))
        elif index == 1:
            self.history_view.refresh()
        elif index == 2:
            self.tracker_view.refresh()
        elif index == 3:
            self.settings_view.refresh()

    def _read_config_mtime(self, path: Path | None = None) -> float:
        target = path or self.config_path
        try:
            return float(os.path.getmtime(target))
        except OSError:
            return 0.0

    def _mirror_toggles_to_smartrpc_config(self) -> None:
        try:
            if self.smartrpc_config_path.resolve() == self.config_path.resolve():
                return
            if not self.smartrpc_config_path.parent.exists():
                return
            sr_cfg = AppConfig.load(str(self.smartrpc_config_path))
            sr_cfg.habitly_telemetry_enabled = self.config.habitly_telemetry_enabled
            sr_cfg.discord_rpc_enabled = self.config.discord_rpc_enabled
            if self.config.habitly_uid:
                sr_cfg.habitly_uid = self.config.habitly_uid
            sr_cfg.save(str(self.smartrpc_config_path))
            self._smartrpc_config_mtime = self._read_config_mtime(self.smartrpc_config_path)
        except Exception:
            pass

    def _reload_external_config_if_changed(self) -> bool:
        """Detect changes written to shared Google session or rpc_config.json by SmartRPC."""
        cur_sess_mtime = get_session_mtime()
        if cur_sess_mtime != self._session_mtime:
            self._session_mtime = cur_sess_mtime
            changed, _old_uid, new_uid = self.firebase_svc.reload_shared_session()
            if changed:
                self.config.habitly_uid = new_uid
                self.config.save(str(self.config_path))
                self._config_mtime = self._read_config_mtime(self.config_path)
                self.rpc_worker.refresh()
                self._refresh_all()
                if new_uid and self.firebase_svc.is_cloud_signed_in:
                    self._trigger_cloud_load()
                else:
                    self._save_pill.setText("● Local cache mode")

        local_mtime = self._read_config_mtime(self.config_path)
        sr_mtime = self._read_config_mtime(self.smartrpc_config_path)

        source_path = None
        if sr_mtime > 0.0 and sr_mtime != self._smartrpc_config_mtime and (
            self.smartrpc_config_path.resolve() != self.config_path.resolve()
        ):
            self._smartrpc_config_mtime = sr_mtime
            source_path = self.smartrpc_config_path
        elif local_mtime > 0.0 and local_mtime != self._config_mtime:
            self._config_mtime = local_mtime
            source_path = self.config_path

        if source_path is None:
            return False

        reloaded = AppConfig.load(str(source_path))
        changed_telemetry = reloaded.habitly_telemetry_enabled != self.config.habitly_telemetry_enabled
        changed_discord = reloaded.discord_rpc_enabled != self.config.discord_rpc_enabled
        changed_sync = reloaded.sync_remote_setting != self.config.sync_remote_setting
        if not (changed_telemetry or changed_discord or changed_sync):
            return False
        self.config.habitly_telemetry_enabled = reloaded.habitly_telemetry_enabled
        self.config.discord_rpc_enabled = reloaded.discord_rpc_enabled
        self.config.sync_remote_setting = reloaded.sync_remote_setting
        if reloaded.habitly_uid:
            self.config.habitly_uid = reloaded.habitly_uid
        if reloaded.habitly_service_account_path:
            self.config.habitly_service_account_path = reloaded.habitly_service_account_path
        self.config.habitly_flush_interval = reloaded.habitly_flush_interval
        if source_path == self.smartrpc_config_path:
            self.config.save(str(self.config_path))
            self._config_mtime = self._read_config_mtime(self.config_path)

        self.store.state.setdefault("settings", {})["rpcSyncEnabled"] = bool(self.config.habitly_telemetry_enabled)
        today_key = HabitlyStore.today_date_key()
        if today_key in self.store.telemetry_by_date:
            self.store.telemetry_by_date[today_key]["status"] = "online" if self.config.habitly_telemetry_enabled else "paused"
            self.store.today_telemetry = self.store.telemetry_by_date[today_key]
        self.tray.sync_toggles(self.config.discord_rpc_enabled, self.config.habitly_telemetry_enabled)
        self.rpc_worker.refresh()
        self.settings_view.refresh()
        if changed_telemetry and self.firebase_svc.is_cloud_signed_in:
            self._run_task(CloudTaskThread(self.firebase_svc, "push_sync", self.config.habitly_telemetry_enabled))
        self.dashboard_view.refresh_telemetry_only(getattr(self, "_latest_rpc_state", None))
        return True

    def _merge_day_telemetry(self, date_str: str, incoming: dict | None) -> None:
        if not incoming:
            return
        cur = self.store.telemetry_by_date.get(date_str) or {}
        apps: dict[str, float] = {}
        for src in (cur.get("apps") or {}, incoming.get("apps") or {}):
            for k, v in src.items():
                apps[k] = max(apps.get(k, 0.0), float(v or 0.0))
        app_cats = dict(cur.get("appCategories") or {})
        app_cats.update(incoming.get("appCategories") or {})
        logs = incoming.get("logs") if incoming.get("logs") else (cur.get("logs") or [])
        status_val = str(incoming.get("status") or cur.get("status") or "")
        self.store.telemetry_by_date[date_str] = {
            "gamingMinutes": round(max(float(cur.get("gamingMinutes") or 0.0), float(incoming.get("gamingMinutes") or 0.0)), 2),
            "focusMinutes": round(max(float(cur.get("focusMinutes") or 0.0), float(incoming.get("focusMinutes") or 0.0)), 2),
            "otherMinutes": round(max(float(cur.get("otherMinutes") or 0.0), float(incoming.get("otherMinutes") or 0.0)), 2),
            "apps": apps,
            "appCategories": app_cats,
            "logs": list(logs),
            "source": incoming.get("source") or cur.get("source") or "smart-rpc",
            "status": status_val,
        }

    # ------------------------------------------------------------------ Refresh & Sync
    def _refresh_all(self) -> None:
        now = datetime.now()
        self._date_lbl.setText(now.strftime("%A, %d %B").upper())
        hr = now.hour
        self._greeting_lbl.setText("Good morning." if hr < 12 else ("Good afternoon." if hr < 18 else "Good evening."))
        name = self.firebase_svc.display_name
        self._user_lbl.setText(name)
        self._avatar_lbl.setText((name[:1] or "H").upper())
        self._auth_btn.setVisible(not self.firebase_svc.is_cloud_signed_in)

        self.tray.sync_toggles(self.config.discord_rpc_enabled, self.config.habitly_telemetry_enabled)
        self.dashboard_view.refresh(getattr(self, "_latest_rpc_state", None))
        self.history_view.refresh()
        self.tracker_view.refresh()
        self.settings_view.refresh()

    def _mark_dirty_and_cache(self) -> None:
        self.store.dirty = True
        self.firebase_svc.save_local_cache(self.store.state, self.store.telemetry_by_date)
        self._save_pill.setText("● Changes waiting to sync" if self.firebase_svc.is_cloud_signed_in else "● Saved locally")

    def _autosave_tick(self) -> None:
        self._autosave_ticks += 1
        self._reload_external_config_if_changed()
        today_key = HabitlyStore.today_date_key()
        if today_key != self._last_active_date:
            self._last_active_date = today_key
            new_locks = self.store.auto_lock_expired_days()
            self.store.today_telemetry = self.store.telemetry_by_date.get(today_key)
            if new_locks and self.firebase_svc.is_cloud_signed_in:
                task = CloudTaskThread(self.firebase_svc, "lock_day", (dict(self.store.state), new_locks))
                task.saved.connect(self._on_cloud_saved)
                self._run_task(task)
            self._refresh_all()

        merged_tel = self.store.merged_today_telemetry()
        if merged_tel:
            self._merge_day_telemetry(today_key, merged_tel)
            self.store.today_telemetry = self.store.telemetry_by_date.get(today_key)
        self.firebase_svc.save_local_cache(self.store.state, self.store.telemetry_by_date)

        if not self.store.dirty:
            if (
                merged_tel
                and self.config.habitly_telemetry_enabled
                and self.store.state.get("settings", {}).get("rpcSyncEnabled", True)
                and self.firebase_svc.is_cloud_signed_in
            ):
                task = CloudTaskThread(self.firebase_svc, "save_telemetry", (today_key, merged_tel))
                self._run_task(task)
            elif (self._autosave_ticks % 2 == 0) and self.firebase_svc.is_cloud_signed_in:
                self._trigger_cloud_load()
            return
        if not self.firebase_svc.is_cloud_signed_in:
            self.store.dirty = False
            self._save_pill.setText("● Saved locally")
            self._side_save_lbl.setText("● Local cache synced")
            return
        self._save_pill.setText("● Syncing to cloud…")
        task = CloudTaskThread(
            self.firebase_svc,
            "save_state",
            (dict(self.store.state), today_key, merged_tel if self.config.habitly_telemetry_enabled else None),
        )
        task.saved.connect(self._on_cloud_saved)
        self._run_task(task)

    def _on_telemetry_flushed(self) -> None:
        today_key = HabitlyStore.today_date_key()
        merged_tel = self.store.merged_today_telemetry()
        if merged_tel:
            self._merge_day_telemetry(today_key, merged_tel)
            self.firebase_svc.save_local_cache(self.store.state, self.store.telemetry_by_date)
            if self.firebase_svc.is_cloud_signed_in and self.config.habitly_telemetry_enabled:
                task = CloudTaskThread(self.firebase_svc, "save_telemetry", (today_key, merged_tel))
                self._run_task(task)
        self._trigger_cloud_load()

    def _on_cloud_saved(self, ok: bool, msg: str) -> None:
        if ok:
            self.store.dirty = False
        self._save_pill.setText(f"● {msg}")
        self._side_save_lbl.setText(f"● {msg}")

    def _trigger_cloud_load(self) -> None:
        if not self.firebase_svc.is_cloud_signed_in:
            return
        task = CloudTaskThread(self.firebase_svc, "load_all")
        task.loaded.connect(self._on_cloud_loaded)
        self._run_task(task)

    def _on_cloud_loaded(self, cloud_state, today_tel) -> None:
        if cloud_state and not self.store.dirty:
            self.store.state = cloud_state
            expired_locks = self.store.auto_lock_expired_days()
            if expired_locks and self.firebase_svc.is_cloud_signed_in:
                lock_task = CloudTaskThread(self.firebase_svc, "lock_day", (dict(self.store.state), expired_locks))
                lock_task.saved.connect(self._on_cloud_saved)
                self._run_task(lock_task)
            remote_sync = cloud_state.get("settings", {}).get("rpcSyncEnabled")
            if isinstance(remote_sync, bool) and self.config.sync_remote_setting:
                if remote_sync != self.config.habitly_telemetry_enabled:
                    self.config.habitly_telemetry_enabled = remote_sync
                    self.config.save(str(self.config_path))
                    self._config_mtime = self._read_config_mtime()
                    self.rpc_worker.refresh()
        if today_tel:
            today_key = HabitlyStore.today_date_key()
            self._merge_day_telemetry(today_key, today_tel)
            self.store.today_telemetry = self.store.telemetry_by_date.get(today_key)
            if (
                self.config.habitly_telemetry_enabled
                and self.store.state.get("settings", {}).get("rpcSyncEnabled", True)
                and str(today_tel.get("status") or "").lower() not in ("paused", "offline")
            ):
                self.store.apply_today_telemetry_rules()
        self.firebase_svc.save_local_cache(self.store.state, self.store.telemetry_by_date)
        self._save_pill.setText("● Cloud synced" if self.firebase_svc.is_cloud_signed_in else "● Saved locally")
        self._side_save_lbl.setText("● Cloud synced")
        self._refresh_all()

    def _run_task(self, task: CloudTaskThread) -> None:
        self._active_tasks = [t for t in self._active_tasks if t.isRunning()]
        self._active_tasks.append(task)
        task.start()

    # ------------------------------------------------------------------ Event Handlers
    def _on_today_habit_toggled(self, habit_idx: int, checked: bool) -> None:
        today = date.today()
        if not self.store.set_value(today.year, today.month, habit_idx, today.day, checked):
            self.dashboard_view.refresh(getattr(self, "_latest_rpc_state", None))
            return
        self._mark_dirty_and_cache()
        self.dashboard_view.refresh(getattr(self, "_latest_rpc_state", None))
        if self._pages.currentIndex() == 2:
            self.tracker_view.refresh()

    def _on_lock_day_clicked(self) -> None:
        today = date.today()
        if self.store.is_day_locked(today.year, today.month, today.day):
            return
        reply = QMessageBox.question(
            self,
            "Lock the day",
            "Lock today's progress? Once locked, today's habits cannot be edited until tomorrow.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        rec, is_new = self.store.lock_day(today.year, today.month, today.day, auto_locked=False)
        if not is_new:
            return
        self._mark_dirty_and_cache()
        self._refresh_all()
        if self.firebase_svc.is_cloud_signed_in:
            self._save_pill.setText("● Locking day in cloud…")
            task = CloudTaskThread(self.firebase_svc, "lock_day", (dict(self.store.state), [rec]))
            task.saved.connect(self._on_cloud_saved)
            self._run_task(task)
        fish_word = "fish" if rec["remaining"] == 1 else "fishes"
        self.tray.showMessage(
            APP_TITLE,
            f"You are done for the day with {rec['remaining']} {fish_word} left in aquarium.",
            QSystemTrayIcon.Information,
            3000,
        )

    def _on_tracker_cell_toggled(self, habit_idx: int, day: int, checked: bool) -> None:
        if not self.store.set_value(self.store.selected_year, self.store.selected_month, habit_idx, day, checked):
            self.tracker_view.refresh()
            return
        self._mark_dirty_and_cache()
        self.tracker_view.refresh()

    def _on_period_changed(self) -> None:
        self.dashboard_view.refresh(getattr(self, "_latest_rpc_state", None))

    def _on_history_tab_date_requested(self, date_str: str) -> None:
        if date_str != HabitlyStore.today_date_key() and self.firebase_svc.is_cloud_signed_in:
            task = CloudTaskThread(self.firebase_svc, "load_telemetry", date_str)
            task.history_telemetry_loaded.connect(self._on_history_tel_loaded)
            self._run_task(task)

    def _on_history_day_selected(self, day: int) -> None:
        d_key = self.store.date_key(self.store.selected_year, self.store.selected_month, day)
        if d_key != HabitlyStore.today_date_key() and self.firebase_svc.is_cloud_signed_in:
            task = CloudTaskThread(self.firebase_svc, "load_telemetry", d_key)
            task.history_telemetry_loaded.connect(self._on_history_tel_loaded)
            self._run_task(task)

    def _on_history_tel_loaded(self, date_str: str, tel) -> None:
        if tel:
            self._merge_day_telemetry(date_str, tel)
            self.firebase_svc.save_local_cache(self.store.state, self.store.telemetry_by_date)
            if self.store.selected_history_day:
                self.dashboard_view._render_day_details(self.store.selected_history_day)
            if self._pages.currentIndex() == 1:
                self.history_view.refresh()

    def _on_habits_edited(self) -> None:
        self._mark_dirty_and_cache()
        self.dashboard_view.refresh(getattr(self, "_latest_rpc_state", None))
        self.tracker_view.refresh()

    def _on_toggles_changed(self) -> None:
        self.config.save(str(self.config_path))
        self._config_mtime = self._read_config_mtime(self.config_path)
        self._mirror_toggles_to_smartrpc_config()
        self.store.state.setdefault("settings", {})["rpcSyncEnabled"] = bool(self.config.habitly_telemetry_enabled)
        today_key = HabitlyStore.today_date_key()
        if today_key in self.store.telemetry_by_date:
            self.store.telemetry_by_date[today_key]["status"] = "online" if self.config.habitly_telemetry_enabled else "paused"
            self.store.today_telemetry = self.store.telemetry_by_date[today_key]
        self.tray.sync_toggles(self.config.discord_rpc_enabled, self.config.habitly_telemetry_enabled)
        self.rpc_worker.push_habitly_sync(self.config.habitly_telemetry_enabled)
        if self.firebase_svc.is_cloud_signed_in:
            self._run_task(CloudTaskThread(self.firebase_svc, "push_sync", self.config.habitly_telemetry_enabled))
        self.rpc_worker.refresh()
        self.dashboard_view.refresh_telemetry_only(getattr(self, "_latest_rpc_state", None))

    def _on_tray_discord(self, checked: bool) -> None:
        self.config.discord_rpc_enabled = bool(checked)
        self._on_toggles_changed()
        self.settings_view.refresh()

    def _on_tray_habitly(self, checked: bool) -> None:
        self.config.habitly_telemetry_enabled = bool(checked)
        self.store.state["settings"]["rpcSyncEnabled"] = bool(checked)
        self._on_toggles_changed()
        self.settings_view.refresh()

    def _on_rpc_settings_saved(self) -> None:
        self.config.save(str(self.config_path))
        self._config_mtime = self._read_config_mtime()
        sa_path = resolve_external_sa_path(self.config.habitly_service_account_path)
        if self.config.habitly_uid and os.path.exists(sa_path):
            self.firebase_svc.configure_service_account(self.config.habitly_uid, sa_path)
        self.rpc_worker.refresh()

    def _on_remote_habitly_sync(self, enabled: bool) -> None:
        if not self.config.sync_remote_setting:
            return
        self.config.habitly_telemetry_enabled = bool(enabled)
        self.config.save(str(self.config_path))
        self._config_mtime = self._read_config_mtime()
        self.store.state["settings"]["rpcSyncEnabled"] = bool(enabled)
        today_key = HabitlyStore.today_date_key()
        if today_key in self.store.telemetry_by_date:
            self.store.telemetry_by_date[today_key]["status"] = "online" if enabled else "paused"
            self.store.today_telemetry = self.store.telemetry_by_date[today_key]
        self.tray.sync_toggles(self.config.discord_rpc_enabled, self.config.habitly_telemetry_enabled)
        self.settings_view.refresh()
        self.dashboard_view.refresh_telemetry_only(getattr(self, "_latest_rpc_state", None))

    def _on_rpc_state(self, state: dict) -> None:
        self._reload_external_config_if_changed()
        self._latest_rpc_state = state
        telemetry_on = bool(
            self.config.habitly_telemetry_enabled
            and state.get("habitly_telemetry_enabled", True)
            and self.store.state.get("settings", {}).get("rpcSyncEnabled", True)
        )
        today_key = HabitlyStore.today_date_key()
        changed = 0
        if telemetry_on:
            live_snap = self.rpc_worker.get_live_snapshot()
            live_snap["status"] = "online"
            self.store.live_telemetry = live_snap
            self._merge_day_telemetry(today_key, live_snap)
            changed = self.store.apply_today_telemetry_rules()
        elif today_key in self.store.telemetry_by_date:
            self.store.telemetry_by_date[today_key]["status"] = "paused"
            self.store.today_telemetry = self.store.telemetry_by_date[today_key]
        if changed:
            self._mark_dirty_and_cache()
            if self._pages.currentIndex() == 0:
                self.dashboard_view.refresh(state)
                return
        if self._pages.currentIndex() == 0:
            self.dashboard_view.refresh_telemetry_only(state)
        elif self._pages.currentIndex() == 1:
            self.history_view.refresh()

    def _open_signin_dialog(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("Sign in to Habitly Pro")
        dlg.setWindowIcon(self._icon)
        dlg.setMinimumWidth(400)
        dlg.setStyleSheet(HABITLY_QSS)
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(24, 24, 24, 24)
        lay.setSpacing(14)

        t = QLabel("Sign in with Google")
        t.setObjectName("CardTitle")
        s = QLabel(
            "Use the same Google account as Habitly Web so all habits, day locks, and Smart-RPC telemetry stay synchronized automatically."
        )
        s.setObjectName("CardSub")
        s.setWordWrap(True)
        lay.addWidget(t)
        lay.addWidget(s)

        g_btn = QPushButton("Continue with Google")
        g_btn.setObjectName("PrimaryBtn")
        g_btn.setCursor(Qt.PointingHandCursor)
        g_btn.clicked.connect(lambda: (dlg.accept(), self._on_auth_google()))
        lay.addWidget(g_btn)
        dlg.exec()

    def _on_auth_google(self, client_id: str = "", client_secret: str = "") -> None:
        cid = client_id.strip() or self.firebase_svc.oauth_config.get("client_id", "")
        csec = client_secret.strip() or self.firebase_svc.oauth_config.get("client_secret", "")
        if cid:
            self.firebase_svc.save_oauth_config(cid, csec)
        self._save_pill.setText("● Waiting for Google Sign-In…")
        task = CloudTaskThread(self.firebase_svc, "google_signin", (cid, csec))
        task.google_signed_in.connect(self._on_google_signin_done)
        self._run_task(task)

    def _on_google_signin_done(self, sess, err: str) -> None:
        self.bring_to_front()
        if not sess:
            self._save_pill.setText("● Google Sign-In failed")
            QMessageBox.warning(self, APP_TITLE, f"Google sign-in failed:\n{err}")
            return
        self._session_mtime = get_session_mtime()
        self.config.habitly_uid = sess["uid"]
        self.config.save(str(self.config_path))
        self._mirror_toggles_to_smartrpc_config()
        self.rpc_worker.refresh()
        self._refresh_all()
        self._trigger_cloud_load()
        QMessageBox.information(
            self,
            APP_TITLE,
            f"Signed in with Google as {self.firebase_svc.display_name}.\nHabitly Pro & SmartRPC are now linked!",
        )

    def _on_auth_logout(self) -> None:
        self.firebase_svc.clear_session()
        self._session_mtime = get_session_mtime()
        self.config.habitly_uid = ""
        self.config.save(str(self.config_path))
        self.rpc_worker.refresh()
        self._refresh_all()

    def _on_backup_or_reset(self) -> None:
        self._mark_dirty_and_cache()
        self._autosave_tick()
        self._refresh_all()

    def _on_data_reset(self) -> None:
        self.store.state = create_default_state()
        self._on_backup_or_reset()

    # ------------------------------------------------------------------ Window & Tray Lifecycle
    def _on_tray_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.bring_to_front()

    def bring_to_front(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event) -> None:
        if not self._quitting:
            event.ignore()
            self.hide()
            if not self._tray_hint_shown:
                self._tray_hint_shown = True
                self.tray.showMessage(
                    APP_TITLE,
                    "Habitly Pro is minimized to the system tray. Telemetry continues running.",
                    QSystemTrayIcon.Information,
                    2500,
                )
            return
        self._shutdown()
        event.accept()

    def _shutdown(self) -> None:
        self._autosave_timer.stop()
        self.dashboard_view._aquarium._timer.stop()
        today_key = HabitlyStore.today_date_key()
        merged_tel = self.store.merged_today_telemetry()
        if merged_tel:
            self._merge_day_telemetry(today_key, merged_tel)
        self.firebase_svc.save_local_cache(self.store.state, self.store.telemetry_by_date)
        if self.firebase_svc.is_cloud_signed_in:
            if self.store.dirty:
                try:
                    self.firebase_svc.save_user_state(dict(self.store.state))
                except Exception:
                    pass
            if merged_tel and self.config.habitly_telemetry_enabled:
                try:
                    self.firebase_svc.save_telemetry_snapshot(today_key, merged_tel)
                except Exception:
                    pass
        self.show_watcher.stop()
        self.rpc_worker.stop()
        self.tray.hide()

    def quit_app(self) -> None:
        self._quitting = True
        self._shutdown()
        QApplication.quit()
