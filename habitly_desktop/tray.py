"""Native QSystemTrayIcon controller for Habitly Pro."""

from __future__ import annotations

from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from habitly_desktop import APP_TITLE, APP_VERSION


class HabitlyTray(QSystemTrayIcon):
    """System tray with Open, independent Discord/Habitly toggles, and Quit."""

    def __init__(self, icon: QIcon, parent=None):
        super().__init__(icon, parent)
        self.setToolTip(f"{APP_TITLE} v{APP_VERSION}")

        menu = QMenu()
        self.status_act = QAction(f"{APP_TITLE} v{APP_VERSION}", self)
        self.status_act.setEnabled(False)
        menu.addAction(self.status_act)
        menu.addSeparator()

        self.open_act = QAction("Open Habitly Pro", self)
        menu.addAction(self.open_act)
        menu.addSeparator()

        self.discord_act = QAction("Show Activity on Discord", self)
        self.discord_act.setCheckable(True)
        menu.addAction(self.discord_act)

        self.habitly_act = QAction("Sync Telemetry to Habitly", self)
        self.habitly_act.setCheckable(True)
        menu.addAction(self.habitly_act)
        menu.addSeparator()

        self.quit_act = QAction("Quit Habitly Pro", self)
        menu.addAction(self.quit_act)

        self.setContextMenu(menu)

    def sync_toggles(self, discord_enabled: bool, habitly_enabled: bool) -> None:
        self.discord_act.blockSignals(True)
        self.discord_act.setChecked(bool(discord_enabled))
        self.discord_act.blockSignals(False)

        self.habitly_act.blockSignals(True)
        self.habitly_act.setChecked(bool(habitly_enabled))
        self.habitly_act.blockSignals(False)

        d_lbl = "ON" if discord_enabled else "OFF"
        h_lbl = "ON" if habitly_enabled else "OFF"
        self.status_act.setText(f"{APP_TITLE} • Discord {d_lbl} • Habitly {h_lbl}")
