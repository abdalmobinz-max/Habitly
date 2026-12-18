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
    auth_google_requested = Signal()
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
                "Persist whole-day gaming, focus & media minutes and sync every 30 seconds",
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

        self._rpc_adv_btn = QPushButton("▸ Advanced: Manual UID / Service Account")
        self._rpc_adv_btn.setFlat(True)
        self._rpc_adv_btn.setCursor(Qt.PointingHandCursor)
        self._rpc_adv_btn.setStyleSheet("color: #78817b; text-align: left; font-size: 12px; padding: 2px 0;")
        self._rpc_adv_btn.clicked.connect(self._toggle_rpc_advanced)
        rl.addWidget(self._rpc_adv_btn, alignment=Qt.AlignLeft)

        self._rpc_adv_box = QWidget()
        self._rpc_adv_box.setVisible(False)
        adv_l = QVBoxLayout(self._rpc_adv_box)
        adv_l.setContentsMargins(0, 2, 0, 2)
        adv_l.setSpacing(8)

        uid_lbl = QLabel("Habitly UID")
        uid_lbl.setObjectName("FormLabel")
        uid_lbl.setFixedWidth(92)
        uid_row = QHBoxLayout()
        uid_row.addWidget(uid_lbl)
        self._uid_edit = QLineEdit()
        self._uid_edit.setPlaceholderText("Auto-filled on Google Sign-In")
        uid_row.addWidget(self._uid_edit, stretch=1)
        adv_l.addLayout(uid_row)

        sa_lbl = QLabel("Service JSON")
        sa_lbl.setObjectName("FormLabel")
        sa_lbl.setFixedWidth(92)
        sa_row = QHBoxLayout()
        sa_row.addWidget(sa_lbl)
        self._sa_edit = QLineEdit()
        self._sa_edit.setPlaceholderText("Optional headless habitly-service-account.json")
        browse_sa = QPushButton("Browse…")
        browse_sa.setObjectName("SecondaryBtn")
        browse_sa.clicked.connect(self._browse_sa)
        sa_row.addWidget(self._sa_edit, stretch=1)
        sa_row.addWidget(browse_sa)
        adv_l.addLayout(sa_row)
        rl.addWidget(self._rpc_adv_box)

        flush_lbl = QLabel("Sync interval")
        flush_lbl.setObjectName("FormLabel")
        flush_lbl.setFixedWidth(92)
        rpc_btns = QHBoxLayout()
        rpc_btns.addWidget(flush_lbl)
        self._flush_spin = QDoubleSpinBox()
        self._flush_spin.setButtonSymbols(QDoubleSpinBox.NoButtons)
        self._flush_spin.setDecimals(0)
        self._flush_spin.setSuffix(" s")
        self._flush_spin.setAlignment(Qt.AlignCenter)
        self._flush_spin.setFixedWidth(74)
        self._flush_spin.setRange(15.0, 1800.0)
        self._flush_spin.setSingleStep(30.0)
        save_rpc = QPushButton("Save && Apply")
        save_rpc.setObjectName("PrimaryBtn")
        save_rpc.setCursor(Qt.PointingHandCursor)
        save_rpc.clicked.connect(self._save_rpc_fields)
        flush_btn = QPushButton("Flush Now")
        flush_btn.setObjectName("SecondaryBtn")
        flush_btn.setCursor(Qt.PointingHandCursor)
        flush_btn.clicked.connect(self.flush_requested.emit)
        rpc_btns.addWidget(self._flush_spin)
        rpc_btns.addStretch()
        rpc_btns.addWidget(save_rpc)
        rpc_btns.addWidget(flush_btn)
        rl.addLayout(rpc_btns)
        right_col.addWidget(rpc_card)

        # Single Universal Google Account Card
        auth_card = QFrame()
        auth_card.setObjectName("Card")
        al = QVBoxLayout(auth_card)
        al.setContentsMargins(20, 18, 20, 18)
        al.setSpacing(10)
        at = QLabel("Google Account & Cloud Sync")
        at.setObjectName("CardTitle")
        self._auth_status_lbl = QLabel("Not signed in — sign in with the same Google account as Habitly Web.")
        self._auth_status_lbl.setObjectName("CardSub")
        self._auth_status_lbl.setWordWrap(True)
        al.addWidget(at)
        al.addWidget(self._auth_status_lbl)

        self._google_btn = QPushButton("Continue with Google")
        self._google_btn.setObjectName("PrimaryBtn")
        self._google_btn.setCursor(Qt.PointingHandCursor)
        self._google_btn.clicked.connect(self.auth_google_requested.emit)
        al.addWidget(self._google_btn)

        auth_btn_row = QHBoxLayout()
        self._copy_uid_btn = QPushButton("Copy UID")
        self._copy_uid_btn.setObjectName("SecondaryBtn")
        self._copy_uid_btn.setCursor(Qt.PointingHandCursor)
        self._copy_uid_btn.clicked.connect(self._copy_uid)
        self._signout_btn = QPushButton("Sign out")
        self._signout_btn.setObjectName("SecondaryBtn")
        self._signout_btn.setCursor(Qt.PointingHandCursor)
        self._signout_btn.clicked.connect(self.auth_logout_requested.emit)
        auth_btn_row.addWidget(self._copy_uid_btn)
        auth_btn_row.addWidget(self._signout_btn)
        auth_btn_row.addStretch()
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
                mins_spin.setButtonSymbols(QSpinBox.NoButtons)
                mins_spin.setSuffix(" m")
                mins_spin.setAlignment(Qt.AlignCenter)
                mins_spin.setRange(1, 1440)
                mins_spin.setValue(int(cur_rule.get("minutes") or 60))
                mins_spin.setEnabled(r_type != "none")
                mins_spin.setFixedWidth(70)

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

            if self.firebase_svc.uid:
                self._auth_status_lbl.setText(
                    f"Signed in with Google as {self.firebase_svc.display_name} — linked across Habitly Pro & SmartRPC."
                )
                self._google_btn.setText("Switch Google Account")
                self._copy_uid_btn.setVisible(True)
                self._signout_btn.setVisible(True)
            else:
                self._auth_status_lbl.setText(
                    "Not signed in — continue once with Google to connect Habitly Web, Desktop & SmartRPC automatically."
                )
                self._google_btn.setText("Continue with Google")
                self._copy_uid_btn.setVisible(False)
                self._signout_btn.setVisible(False)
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

    def _toggle_rpc_advanced(self) -> None:
        vis = not self._rpc_adv_box.isVisible()
        self._rpc_adv_box.setVisible(vis)
        self._rpc_adv_btn.setText(
            ("▾ " if vis else "▸ ") + "Advanced: Manual UID / Service Account"
        )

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

    def _copy_uid(self) -> None:
        from PySide6.QtWidgets import QApplication
        uid = self.firebase_svc.uid or self.config.habitly_uid
        if uid:
            QApplication.clipboard().setText(uid)
            QMessageBox.information(self, "Habitly Pro", "Firebase UID copied to clipboard.")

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
