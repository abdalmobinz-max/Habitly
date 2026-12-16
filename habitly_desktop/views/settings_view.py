"""Native Habitly Pro Settings, Auto-Habit Rules, Cloud Auth, and Telemetry Config View."""

from __future__ import annotations

import json
import os
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from habitly_desktop.store import HabitlyStore, normalize_rule, normalize_state
from habitly_desktop.theme import HabitlyToggle


def _clear_layout(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w is not None:
            w.deleteLater()


class SettingsView(QScrollArea):
    """Native Settings page for habits, telemetry rules, Smart-RPC toggles, and cloud auth."""

    habits_changed = Signal()
    toggles_changed = Signal()
    rpc_settings_saved = Signal()
    flush_requested = Signal()
    auth_login_requested = Signal(str, str, bool)  # email, password, create_account
    auth_google_requested = Signal(str, str)  # client_id, client_secret
    auth_uid_connect_requested = Signal(str, str)  # uid, display_name
    auth_logout_requested = Signal()
    backup_restored = Signal()
    data_reset = Signal()

    def __init__(self, store: HabitlyStore, config: Any, firebase_svc: Any, parent: QWidget | None = None):
        super().__init__(parent)
        self.store = store
        self.config = config
        self.firebase_svc = firebase_svc
        self._syncing_ui = False

        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)

        content = QWidget()
        content.setObjectName("ScrollContent")
        self.setWidget(content)

        root = QVBoxLayout(content)
        root.setContentsMargins(0, 0, 8, 24)
        root.setSpacing(18)

        hdr = QLabel("Settings")
        hdr.setObjectName("PageTitle")
        sub = QLabel("Manage habits, Smart-RPC toggles, native cloud sync, and backups.")
        sub.setObjectName("CardSub")
        root.addWidget(hdr)
        root.addWidget(sub)

        cols = QHBoxLayout()
        cols.setSpacing(18)

        # Left column: Habits & Auto-Habit Rules
        left_card = QFrame()
        left_card.setObjectName("Card")
        ll = QVBoxLayout(left_card)
        ll.setContentsMargins(20, 18, 20, 18)
        ll.setSpacing(12)
        lt = QLabel("Your habits")
        lt.setObjectName("CardTitle")
        ls = QLabel("Edit habits or attach optional Smart-RPC auto-completion rules.")
        ls.setObjectName("CardSub")
        ll.addWidget(lt)
        ll.addWidget(ls)

        self._habit_rows_layout = QVBoxLayout()
        self._habit_rows_layout.setSpacing(8)
        ll.addLayout(self._habit_rows_layout)

        add_btn = QPushButton("+ Add habit")
        add_btn.setObjectName("PrimaryBtn")
        add_btn.clicked.connect(self._on_add_habit)
        ll.addWidget(add_btn, alignment=Qt.AlignLeft)
        ll.addStretch()
        cols.addWidget(left_card, stretch=6)

        # Right column: Smart-RPC + Cloud Account + Data Backups
        right_col = QVBoxLayout()
        right_col.setSpacing(16)

        # Smart-RPC & Telemetry Card
        rpc_card = QFrame()
        rpc_card.setObjectName("Card")
        rl = QVBoxLayout(rpc_card)
        rl.setContentsMargins(20, 18, 20, 18)
        rl.setSpacing(12)
        rt = QLabel("Smart-RPC & Telemetry Controls")
        rt.setObjectName("CardTitle")
        rs = QLabel("Independent toggles persisted to rpc_config.json and synced with Firestore.")
        rs.setObjectName("CardSub")
        rs.setWordWrap(True)
        rl.addWidget(rt)
        rl.addWidget(rs)

        self._discord_toggle = HabitlyToggle("#5865f2")
        self._discord_toggle.toggled.connect(self._on_discord_toggled)
        rl.addLayout(
            self._make_toggle_row(
                "Show Activity on Discord",
                "Clear Discord status when OFF while keeping telemetry running",
                self._discord_toggle,
            )
        )

        self._habitly_toggle = HabitlyToggle("#255d46")
        self._habitly_toggle.toggled.connect(self._on_habitly_toggled)
        rl.addLayout(
            self._make_toggle_row(
                "Sync Telemetry to Habitly",
                "Buffer gaming, focus & media minutes and flush every 5 minutes",
                self._habitly_toggle,
            )
        )

        self._remote_sync_toggle = HabitlyToggle("#5865f2")
        self._remote_sync_toggle.toggled.connect(self._on_remote_toggled)
        rl.addLayout(
            self._make_toggle_row(
                "Two-Way Remote Sync",
                "Mirror users/{uid}.settings.rpcSyncEnabled from Firestore",
                self._remote_sync_toggle,
            )
        )

        uid_row = QHBoxLayout()
        uid_row.addWidget(QLabel("Habitly UID:"))
        self._uid_edit = QLineEdit()
        self._uid_edit.setPlaceholderText("Firebase Auth UID")
        uid_row.addWidget(self._uid_edit, stretch=1)
        rl.addLayout(uid_row)

        sa_row = QHBoxLayout()
        sa_row.addWidget(QLabel("Service JSON:"))
        self._sa_edit = QLineEdit()
        self._sa_edit.setPlaceholderText("habitly-service-account.json")
        browse_sa = QPushButton("Browse…")
        browse_sa.setObjectName("SecondaryBtn")
        browse_sa.clicked.connect(self._browse_sa)
        sa_row.addWidget(self._sa_edit, stretch=1)
        sa_row.addWidget(browse_sa)
        rl.addLayout(sa_row)

        rpc_btns = QHBoxLayout()
        rpc_btns.addWidget(QLabel("Flush (s):"))
        self._flush_spin = QDoubleSpinBox()
        self._flush_spin.setRange(15.0, 1800.0)
        self._flush_spin.setSingleStep(30.0)
        save_rpc = QPushButton("Save & Apply")
        save_rpc.setObjectName("PrimaryBtn")
        save_rpc.clicked.connect(self._save_rpc_fields)
        flush_btn = QPushButton("Flush Now")
        flush_btn.setObjectName("SecondaryBtn")
        flush_btn.clicked.connect(self.flush_requested.emit)
        rpc_btns.addWidget(self._flush_spin)
        rpc_btns.addWidget(save_rpc)
        rpc_btns.addWidget(flush_btn)
        rl.addLayout(rpc_btns)
        right_col.addWidget(rpc_card)

        # Native Cloud Auth Card
        auth_card = QFrame()
        auth_card.setObjectName("Card")
        al = QVBoxLayout(auth_card)
        al.setContentsMargins(20, 18, 20, 18)
        al.setSpacing(10)
        at = QLabel("Firebase Cloud Account")
        at.setObjectName("CardTitle")
        self._auth_status_lbl = QLabel("Not signed in (local offline cache active)")
        self._auth_status_lbl.setObjectName("CardSub")
        self._auth_status_lbl.setWordWrap(True)
        al.addWidget(at)
        al.addWidget(self._auth_status_lbl)

        self._google_oauth_id_edit = QLineEdit()
        self._google_oauth_id_edit.setPlaceholderText("Optional: Custom Google OAuth Client ID (blank = Firebase default)")
        self._google_oauth_sec_edit = QLineEdit()
        self._google_oauth_sec_edit.setPlaceholderText("Optional: Client Secret")
        self._google_oauth_sec_edit.setEchoMode(QLineEdit.Password)

        google_btn = QPushButton("Continue with Google")
        google_btn.setObjectName("PrimaryBtn")
        google_btn.clicked.connect(
            lambda: self.auth_google_requested.emit(
                self._google_oauth_id_edit.text(),
                self._google_oauth_sec_edit.text(),
            )
        )
        al.addWidget(google_btn)
        al.addWidget(self._google_oauth_id_edit)
        al.addWidget(self._google_oauth_sec_edit)

        self._email_edit = QLineEdit()
        self._email_edit.setPlaceholderText("Email address")
        self._pass_edit = QLineEdit()
        self._pass_edit.setPlaceholderText("Password")
        self._pass_edit.setEchoMode(QLineEdit.Password)
        al.addWidget(self._email_edit)
        al.addWidget(self._pass_edit)

        auth_btn_row = QHBoxLayout()
        signin_btn = QPushButton("Sign in")
        signin_btn.setObjectName("PrimaryBtn")
        signin_btn.clicked.connect(lambda: self.auth_login_requested.emit(self._email_edit.text(), self._pass_edit.text(), False))
        signup_btn = QPushButton("Create account")
        signup_btn.setObjectName("SecondaryBtn")
        signup_btn.clicked.connect(lambda: self.auth_login_requested.emit(self._email_edit.text(), self._pass_edit.text(), True))
        uid_conn_btn = QPushButton("Link UID + Service JSON")
        uid_conn_btn.setObjectName("SecondaryBtn")
        uid_conn_btn.clicked.connect(self._connect_uid_direct)
        signout_btn = QPushButton("Sign out")
        signout_btn.setObjectName("SecondaryBtn")
        signout_btn.clicked.connect(self.auth_logout_requested.emit)
        auth_btn_row.addWidget(signin_btn)
        auth_btn_row.addWidget(signup_btn)
        auth_btn_row.addWidget(uid_conn_btn)
        auth_btn_row.addWidget(signout_btn)
        al.addLayout(auth_btn_row)
        right_col.addWidget(auth_card)

        # Data & Backups Card
        data_card = QFrame()
        data_card.setObjectName("Card")
        dal = QVBoxLayout(data_card)
        dal.setContentsMargins(20, 18, 20, 18)
        dal.setSpacing(10)
        dt = QLabel("Data and backups")
        dt.setObjectName("CardTitle")
        ds = QLabel("Auto-saves every 15 seconds to local cache and cloud. Export a JSON backup anytime.")
        ds.setObjectName("CardSub")
        ds.setWordWrap(True)
        dal.addWidget(dt)
        dal.addWidget(ds)

        data_btns = QHBoxLayout()
        exp_btn = QPushButton("Export backup")
        exp_btn.setObjectName("PrimaryBtn")
        exp_btn.clicked.connect(self._export_backup)
        imp_btn = QPushButton("Import backup")
        imp_btn.setObjectName("SecondaryBtn")
        imp_btn.clicked.connect(self._import_backup)
        rst_btn = QPushButton("Reset all data")
        rst_btn.setObjectName("DangerBtn")
        rst_btn.clicked.connect(self._reset_all)
        data_btns.addWidget(exp_btn)
        data_btns.addWidget(imp_btn)
        data_btns.addWidget(rst_btn)
        dal.addLayout(data_btns)
        right_col.addWidget(data_card)

        cols.addLayout(right_col, stretch=5)
        root.addLayout(cols)

    def _make_toggle_row(self, title: str, sub: str, toggle: HabitlyToggle) -> QHBoxLayout:
        row = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(1)
        t = QLabel(title)
        t.setStyleSheet("font-size: 13px; font-weight: 700; color: #1d2822;")
        s = QLabel(sub)
        s.setObjectName("CardSub")
        s.setWordWrap(True)
        col.addWidget(t)
        col.addWidget(s)
        row.addLayout(col, stretch=1)
        row.addWidget(toggle)
        return row

    def refresh(self) -> None:
        self._syncing_ui = True
        try:
            _clear_layout(self._habit_rows_layout)
            configs = self.store.state["habitConfigs"]
            can_del = len(configs) > 1
            for idx, habit in enumerate(configs):
                row = QWidget()
                rl = QHBoxLayout(row)
                rl.setContentsMargins(0, 0, 0, 0)
                rl.setSpacing(6)

                name_edit = QLineEdit(habit["name"])
                name_edit.editingFinished.connect(
                    lambda i=idx, le=name_edit: self._rename_habit(i, le.text())
                )

                rule_cb = QComboBox()
                rule_cb.addItem("Manual", "none")
                rule_cb.addItem("Focus ≥ mins", "focus_min")
                rule_cb.addItem("Gaming ≤ mins", "gaming_max")
                cur_rule = habit.get("rule") or {}
                r_type = cur_rule.get("type") or "none"
                r_idx = rule_cb.findData(r_type)
                if r_idx >= 0:
                    rule_cb.setCurrentIndex(r_idx)

                mins_spin = QSpinBox()
                mins_spin.setRange(1, 1440)
                mins_spin.setValue(int(cur_rule.get("minutes") or 60))
                mins_spin.setEnabled(r_type != "none")
                mins_spin.setFixedWidth(74)

                rule_cb.currentIndexChanged.connect(
                    lambda _=0, i=idx, cb=rule_cb, sp=mins_spin: self._update_rule(i, cb.currentData(), sp.value(), sp)
                )
                mins_spin.valueChanged.connect(
                    lambda val, i=idx, cb=rule_cb, sp=mins_spin: self._update_rule(i, cb.currentData(), val, sp)
                )

                del_btn = QPushButton("✕")
                del_btn.setObjectName("SecondaryBtn")
                del_btn.setFixedWidth(34)
                del_btn.setEnabled(can_del)
                del_btn.clicked.connect(lambda _=False, i=idx: self._delete_habit(i))

                rl.addWidget(name_edit, stretch=1)
                rl.addWidget(rule_cb)
                rl.addWidget(mins_spin)
                rl.addWidget(del_btn)
                self._habit_rows_layout.addWidget(row)

            self._discord_toggle.setChecked(bool(self.config.discord_rpc_enabled))
            self._habitly_toggle.setChecked(bool(self.config.habitly_telemetry_enabled))
            self._remote_sync_toggle.setChecked(bool(self.config.sync_remote_setting))
            self._uid_edit.setText(self.config.habitly_uid or self.firebase_svc.uid)
            self._sa_edit.setText(self.config.habitly_service_account_path)
            self._flush_spin.setValue(float(self.config.habitly_flush_interval))
            self._google_oauth_id_edit.setText(self.firebase_svc.oauth_config.get("client_id", ""))
            self._google_oauth_sec_edit.setText(self.firebase_svc.oauth_config.get("client_secret", ""))

            if self.firebase_svc.uid:
                mode = self.firebase_svc.session.get("authMode", "cloud")
                self._auth_status_lbl.setText(
                    f"Signed in as {self.firebase_svc.display_name} ({mode}) • UID: {self.firebase_svc.uid}"
                )
            else:
                self._auth_status_lbl.setText("Not signed in (local offline cache active)")
        finally:
            self._syncing_ui = False

    def _on_add_habit(self) -> None:
        self.store.add_habit("New habit")
        self.refresh()
        self.habits_changed.emit()

    def _rename_habit(self, idx: int, text: str) -> None:
        configs = self.store.state["habitConfigs"]
        if 0 <= idx < len(configs):
            clean = text.strip() or "Unnamed habit"
            if configs[idx]["name"] != clean:
                configs[idx]["name"] = clean
                self.store.sync_habits_array()
                self.store.dirty = True
                self.habits_changed.emit()

    def _update_rule(self, idx: int, r_type: str, mins: int, spin: QSpinBox) -> None:
        if self._syncing_ui:
            return
        configs = self.store.state["habitConfigs"]
        if not (0 <= idx < len(configs)):
            return
        if r_type == "none":
            configs[idx]["rule"] = None
            spin.setEnabled(False)
        else:
            spin.setEnabled(True)
            configs[idx]["rule"] = normalize_rule({"type": r_type, "minutes": mins})
        self.store.apply_today_telemetry_rules()
        self.store.dirty = True
        self.habits_changed.emit()

    def _delete_habit(self, idx: int) -> None:
        if self.store.remove_habit(idx):
            self.refresh()
            self.habits_changed.emit()

    def _on_discord_toggled(self, checked: bool) -> None:
        if self._syncing_ui:
            return
        self.config.discord_rpc_enabled = bool(checked)
        self.toggles_changed.emit()

    def _on_habitly_toggled(self, checked: bool) -> None:
        if self._syncing_ui:
            return
        self.config.habitly_telemetry_enabled = bool(checked)
        self.store.state["settings"]["rpcSyncEnabled"] = bool(checked)
        self.toggles_changed.emit()

    def _on_remote_toggled(self, checked: bool) -> None:
        if self._syncing_ui:
            return
        self.config.sync_remote_setting = bool(checked)
        self.toggles_changed.emit()

    def _browse_sa(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select habitly-service-account.json",
            os.getcwd(),
            "JSON Files (*.json);;All Files (*)",
        )
        if path:
            self._sa_edit.setText(path)

    def _save_rpc_fields(self) -> None:
        self.config.habitly_uid = self._uid_edit.text().strip()
        self.config.habitly_service_account_path = (
            self._sa_edit.text().strip() or "habitly-service-account.json"
        )
        self.config.habitly_flush_interval = float(self._flush_spin.value())
        self.rpc_settings_saved.emit()
        QMessageBox.information(self, "Habitly Pro", "Smart-RPC & telemetry settings saved.")

    def _connect_uid_direct(self) -> None:
        uid = self._uid_edit.text().strip()
        if not uid:
            QMessageBox.warning(self, "Habitly Pro", "Enter your Firebase UID first.")
            return
        self.config.habitly_uid = uid
        self.config.habitly_service_account_path = (
            self._sa_edit.text().strip() or "habitly-service-account.json"
        )
        self.rpc_settings_saved.emit()
        self.auth_uid_connect_requested.emit(uid, "Habitly user")

    def _export_backup(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Habitly Backup", "habitly-backup.json", "JSON Files (*.json)"
        )
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.store.state, f, indent=2)
        QMessageBox.information(self, "Habitly Pro", "Backup exported.")

    def _import_backup(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Import Habitly Backup", "", "JSON Files (*.json)"
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            if not isinstance(raw, dict) or not isinstance(raw.get("habits"), list):
                raise ValueError("Invalid backup format")
            self.store.state = normalize_state(raw)
            self.store.dirty = True
            self.refresh()
            self.backup_restored.emit()
            QMessageBox.information(self, "Habitly Pro", "Backup restored.")
        except Exception as exc:
            QMessageBox.warning(self, "Habitly Pro", f"Could not import backup: {exc}")

    def _reset_all(self) -> None:
        ans = QMessageBox.question(
            self,
            "Reset all data",
            "Delete every habit and every completion record?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if ans == QMessageBox.Yes:
            self.data_reset.emit()
