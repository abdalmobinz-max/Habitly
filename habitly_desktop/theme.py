"""Habitly Pro visual identity: QSS stylesheet and custom QPainter widgets."""

from __future__ import annotations

import math
from typing import Callable

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPalette, QPen, QRadialGradient
from PySide6.QtWidgets import QAbstractButton, QApplication, QFrame, QSizePolicy, QWidget

PALETTE = {
    "bg": "#f5f7f4",
    "surface": "#ffffff",
    "soft": "#eef2ee",
    "ink": "#1d2822",
    "muted": "#78817b",
    "line": "#e4e9e4",
    "green": "#255d46",
    "deep": "#173e2f",
    "lime": "#dff2b4",
    "blue": "#dce9fa",
    "pink": "#f5dce8",
    "yellow": "#faedc5",
    "danger_bg": "#fbe8e8",
    "danger_fg": "#a23e3e",
}

HABITLY_QSS = """
QMainWindow, QWidget#MainSurface, QScrollArea, QWidget#ScrollContent {
    background-color: #f5f7f4;
    color: #1d2822;
    font-family: "Segoe UI", "DM Sans", sans-serif;
}

QFrame#Sidebar {
    background-color: #173e2f;
    border: none;
}

QLabel#LogoText {
    color: #ffffff;
    font-size: 21px;
    font-weight: 700;
}

QLabel#LogoMark {
    background-color: #dff2b4;
    color: #173e2f;
    border-radius: 11px;
    font-size: 16px;
    font-weight: 800;
}

QLabel#NavSection {
    color: #90a79b;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1px;
    padding-left: 10px;
}

QPushButton#NavBtn {
    background-color: transparent;
    color: #b6c9bd;
    border: none;
    border-radius: 12px;
    padding: 11px 14px;
    text-align: left;
    font-size: 13px;
    font-weight: 600;
}

QPushButton#NavBtn:hover {
    background-color: rgba(255, 255, 255, 0.08);
    color: #ffffff;
}

QPushButton#NavBtn[active="true"] {
    background-color: rgba(255, 255, 255, 0.12);
    color: #ffffff;
}

QFrame#SideFoot {
    background-color: rgba(255, 255, 255, 0.06);
    border-radius: 16px;
}

QLabel#Eyebrow {
    color: #78817b;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1px;
}

QLabel#PageTitle {
    color: #1d2822;
    font-family: "Georgia", "Playfair Display", serif;
    font-size: 28px;
    font-weight: 700;
}

QLabel#SavePill {
    background-color: #ffffff;
    color: #506058;
    border: 1px solid #e4e9e4;
    border-radius: 12px;
    padding: 8px 13px;
    font-size: 11px;
    font-weight: 600;
}

QLabel#AvatarPill {
    background-color: #dff2b4;
    color: #173e2f;
    border-radius: 19px;
    font-weight: 700;
    font-size: 14px;
}

QFrame#HeroCard {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0.5, stop:0 #173e2f, stop:1 #347459);
    border-radius: 24px;
    border: none;
}

QLabel#HeroTitle {
    color: #ffffff;
    font-family: "Georgia", "Playfair Display", serif;
    font-size: 29px;
    font-weight: 700;
}

QLabel#HeroSub {
    color: #c7ded0;
    font-size: 13px;
}

QLabel#MonthBadge {
    background-color: #dff2b4;
    color: #173e2f;
    border-radius: 16px;
    padding: 8px 15px;
    font-size: 12px;
    font-weight: 700;
}

QFrame#Card, QFrame#StatCard {
    background-color: #ffffff;
    border: 1px solid #e4e9e4;
    border-radius: 20px;
}

QFrame#SubCard {
    background-color: #fcfdfc;
    border: 1px solid #e4e9e4;
    border-radius: 16px;
}

QLabel#CardTitle {
    color: #1d2822;
    font-size: 14px;
    font-weight: 700;
}

QLabel#CardSub {
    color: #78817b;
    font-size: 11px;
}

QLabel#StatLabel {
    color: #78817b;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.8px;
}

QLabel#StatBig {
    color: #1d2822;
    font-size: 27px;
    font-weight: 700;
}

QLabel#StatSmall {
    color: #78817b;
    font-size: 11px;
}

QLabel#TelemetryPill {
    background-color: #eef2ee;
    color: #173e2f;
    border-radius: 12px;
    padding: 5px 11px;
    font-size: 11px;
    font-weight: 700;
}

QLabel#TelemetryPill[state="live"] {
    background-color: #dff2b4;
    color: #173e2f;
}

QLabel#TelemetryPill[state="paused"] {
    background-color: #fee2e2;
    color: #b91c1c;
    border: 1px solid #ef4444;
}

QPushButton#PrimaryBtn {
    background-color: #255d46;
    color: #ffffff;
    border: none;
    border-radius: 11px;
    padding: 10px 16px;
    font-weight: 700;
    font-size: 12px;
}

QPushButton#PrimaryBtn:hover {
    background-color: #1e4d3a;
}

QPushButton#SecondaryBtn {
    background-color: #ffffff;
    color: #1d2822;
    border: 1px solid #e4e9e4;
    border-radius: 10px;
    padding: 8px 13px;
    font-weight: 600;
    font-size: 12px;
}

QPushButton#SecondaryBtn:hover {
    background-color: #eef2ee;
}

QPushButton#DangerBtn {
    background-color: #fbe8e8;
    color: #a23e3e;
    border: none;
    border-radius: 11px;
    padding: 10px 15px;
    font-weight: 700;
    font-size: 12px;
}

QPushButton#DangerBtn:hover {
    background-color: #f6d5d5;
}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit {
    background-color: #ffffff;
    color: #1d2822;
    border: 1px solid #d9e1da;
    border-radius: 10px;
    padding: 8px 11px;
    font-size: 12px;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus {
    border-color: #255d46;
}

QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {
    background-color: #f4f7f4;
    color: #9aa49d;
}

QComboBox {
    padding-right: 26px;
}

QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border: none;
    background: transparent;
}

QComboBox::down-arrow {
    width: 0px;
    height: 0px;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid #255d46;
    margin-right: 6px;
}

QComboBox QAbstractItemView {
    background-color: #ffffff;
    color: #1d2822;
    border: 1px solid #d5e2d8;
    border-radius: 10px;
    padding: 4px;
    selection-background-color: #eef6f0;
    selection-color: #173e2f;
    outline: 0;
}

QComboBox QAbstractItemView::item {
    min-height: 26px;
    padding: 5px 10px;
    color: #1d2822;
    border-radius: 6px;
}

QComboBox QAbstractItemView::item:hover {
    background-color: #f3f7f4;
}

QLabel {
    color: #1d2822;
    background: transparent;
}

QLabel#FormLabel {
    color: #415148;
    font-size: 12px;
    font-weight: 700;
}

QDialog, QMessageBox {
    background-color: #ffffff;
    color: #1d2822;
}

QMessageBox QLabel {
    color: #1d2822;
    font-size: 12px;
}

QMessageBox QPushButton {
    background-color: #255d46;
    color: #ffffff;
    border: none;
    border-radius: 9px;
    padding: 7px 16px;
    font-weight: 700;
    font-size: 12px;
    min-width: 72px;
}

QMessageBox QPushButton:hover {
    background-color: #173e2f;
}

QCalendarWidget QWidget {
    background-color: #ffffff;
    color: #1d2822;
}

QCalendarWidget QToolButton {
    color: #173e2f;
    background-color: #eef4ef;
    border-radius: 6px;
    padding: 4px 8px;
    font-weight: 700;
}

QCalendarWidget QAbstractItemView:enabled {
    background-color: #ffffff;
    color: #1d2822;
    selection-background-color: #255d46;
    selection-color: #ffffff;
}

QProgressBar#HabitTrack {
    background-color: #edf1ed;
    border: none;
    border-radius: 4px;
    height: 7px;
    text-align: center;
}

QProgressBar#HabitTrack::chunk {
    background-color: #255d46;
    border-radius: 4px;
}

QTableWidget#TrackerTable {
    background-color: #ffffff;
    border: 1px solid #e4e9e4;
    border-radius: 16px;
    gridline-color: #eef1ee;
    color: #1d2822;
    font-size: 12px;
}

QHeaderView::section {
    background-color: #fafcfa;
    color: #78817b;
    border: none;
    border-bottom: 1px solid #e4e9e4;
    padding: 8px 4px;
    font-size: 10px;
    font-weight: 700;
}

QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 2px;
}

QScrollBar::handle:vertical {
    background: #cfd8d2;
    border-radius: 4px;
    min-height: 24px;
}

QScrollBar:horizontal {
    background: transparent;
    height: 8px;
    margin: 2px;
}

QScrollBar::handle:horizontal {
    background: #cfd8d2;
    border-radius: 4px;
    min-width: 24px;
}
"""


def apply_light_palette(app: QApplication) -> None:
    """Force clean light palette & Fusion style so Windows dark mode never corrupts widgets."""
    app.setStyle("Fusion")
    pal = QPalette()
    pal.setColor(QPalette.Window, QColor("#f5f7f4"))
    pal.setColor(QPalette.WindowText, QColor("#1d2822"))
    pal.setColor(QPalette.Base, QColor("#ffffff"))
    pal.setColor(QPalette.AlternateBase, QColor("#f6f9f6"))
    pal.setColor(QPalette.ToolTipBase, QColor("#173e2f"))
    pal.setColor(QPalette.ToolTipText, QColor("#ffffff"))
    pal.setColor(QPalette.Text, QColor("#1d2822"))
    pal.setColor(QPalette.Button, QColor("#ffffff"))
    pal.setColor(QPalette.ButtonText, QColor("#1d2822"))
    pal.setColor(QPalette.Highlight, QColor("#255d46"))
    pal.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    app.setPalette(pal)


class HabitCheckWidget(QAbstractButton):
    """Web-matched rounded 22x22 checkbox with crisp white checkmark for unlocked & locked states."""

    def __init__(self, size: int = 22, parent: QWidget | None = None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(size, size)
        self.setCursor(Qt.PointingHandCursor)

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        self.setCursor(Qt.PointingHandCursor if self.isEnabled() else Qt.ForbiddenCursor)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = float(self.width())
        h = float(self.height())
        rect = QRectF(1.0, 1.0, w - 2.0, h - 2.0)

        checked = self.isChecked()
        enabled = self.isEnabled()
        hovered = enabled and self.underMouse()

        if checked:
            if enabled:
                fill = QColor("#1e4d3a") if hovered else QColor("#255d46")
            else:
                # Locked checked state matches Web UI muted sage green (.check:checked:disabled)
                fill = QColor("#739586")
            border = fill
        else:
            if enabled:
                fill = QColor("#f7faf8") if hovered else QColor("#ffffff")
                border = QColor("#9bb3a5") if hovered else QColor("#d7ded9")
            else:
                fill = QColor("#f8faf8")
                border = QColor("#dde3df")

        p.setPen(QPen(border, 1.5))
        p.setBrush(fill)
        p.drawRoundedRect(rect, 6.5, 6.5)

        if checked:
            s = w / 22.0
            path = QPainterPath()
            path.moveTo(6.0 * s, 11.4 * s)
            path.lineTo(9.6 * s, 15.1 * s)
            path.lineTo(16.2 * s, 7.2 * s)
            pen = QPen(QColor("#ffffff"), max(2.0, 2.3 * s), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)


class HabitlyToggle(QAbstractButton):
    """Animated pill toggle switch matching Habitly Pro's green/lime styling."""

    def __init__(self, active_color: str = "#255d46", parent: QWidget | None = None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(46, 26)
        self.setCursor(Qt.PointingHandCursor)
        self._active_color = QColor(active_color)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        track_color = self._active_color if self.isChecked() else QColor("#cfd8d2")
        p.setPen(Qt.NoPen)
        p.setBrush(track_color)
        p.drawRoundedRect(0, 0, self.width(), self.height(), 13, 13)
        knob_x = self.width() - 23 if self.isChecked() else 3
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(knob_x, 3, 20, 20)


class DonutWidget(QWidget):
    """Custom-painted circular progress ring matching Habitly's CSS conic-gradient donuts."""

    def __init__(self, ring_color: str = "#255d46", parent: QWidget | None = None):
        super().__init__(parent)
        self._pct = 0.0
        self._ring_color = QColor(ring_color)
        self.setFixedSize(116, 116)

    def set_pct(self, pct: float) -> None:
        self._pct = max(0.0, min(100.0, float(pct)))
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        margin = 10
        rect = QRectF(margin, margin, self.width() - margin * 2, self.height() - margin * 2)

        # Background track
        bg_pen = QPen(QColor("#edf0ed"), 13, Qt.SolidLine, Qt.RoundCap)
        p.setPen(bg_pen)
        p.drawArc(rect, 0, 360 * 16)

        # Foreground arc
        if self._pct > 0:
            fg_pen = QPen(self._ring_color, 13, Qt.SolidLine, Qt.RoundCap)
            p.setPen(fg_pen)
            span = -int(round((self._pct / 100.0) * 360 * 16))
            p.drawArc(rect, 90 * 16, span)

        # Center text
        p.setPen(QColor("#1d2822"))
        font = QFont("Segoe UI", 14, QFont.Bold)
        p.setFont(font)
        p.drawText(self.rect(), Qt.AlignCenter, f"{round(self._pct)}%")


class AquariumWidget(QWidget):
    """Animated Habitly Pro aquarium with swimming fish, swaying plants, and bubbles."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setMinimumHeight(260)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._tick = 0.0
        self._caption = "Loading today's habits..."
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._advance)
        self._timer.start(40)

    def set_caption(self, text: str) -> None:
        self._caption = text
        self.update()

    def _advance(self) -> None:
        self._tick += 0.04
        if self.isVisible():
            self.update()

    def paintEvent(self, _event) -> None:
        w = self.width()
        h = self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        clip = QPainterPath()
        clip.addRoundedRect(QRectF(0, 0, w, h), 20, 20)
        p.setClipPath(clip)

        # Water gradient
        water = QLinearGradient(0, 0, 0, h)
        water.setColorAt(0.0, QColor("#dff1f3"))
        water.setColorAt(0.65, QColor("#75b7cb"))
        water.setColorAt(1.0, QColor("#3c8aa4"))
        p.fillRect(0, 0, w, h, water)

        # Sunlight glow
        glow = QRadialGradient(w * 0.2, h * 0.05, w * 0.45)
        glow.setColorAt(0.0, QColor(255, 255, 255, 145))
        glow.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.fillRect(0, 0, w, h, glow)

        # Bubbles
        bubble_specs = [(0.15, 0.9, 12, 6.0), (0.48, 0.35, 8, 8.0), (0.75, 0.6, 15, 7.0)]
        p.setPen(QPen(QColor(255, 255, 255, 130), 2))
        p.setBrush(Qt.NoBrush)
        for x_frac, phase, size, period in bubble_specs:
            prog = ((self._tick / period) + phase) % 1.0
            bx = w * x_frac + math.sin(self._tick * 2 + phase * 6) * 4
            by = h - 32 - prog * (h - 50)
            p.drawEllipse(QPointF(bx, by), size / 2, size / 2)

        # Fish
        fish_specs = [
            (48, 11.0, 0.0, QColor("#ffaf75")),
            (122, 13.0, 0.42, QColor("#f7d56d")),
            (192, 9.0, 0.78, QColor("#ff8db2")),
        ]
        for fy, period, phase, color in fish_specs:
            prog = ((self._tick / period) + phase) % 1.0
            fx = -60 + prog * (w + 120)
            bob = math.sin(self._tick * 2.5 + phase * 10) * 4
            cy = min(h - 52, fy + bob)

            p.setPen(Qt.NoPen)
            p.setBrush(color)
            p.drawEllipse(QRectF(fx, cy, 42, 22))
            tail = QPainterPath()
            tail.moveTo(fx + 2, cy + 11)
            tail.lineTo(fx - 12, cy + 4)
            tail.lineTo(fx - 12, cy + 18)
            tail.closeSubpath()
            p.drawPath(tail)
            p.setBrush(QColor("#25302b"))
            p.drawEllipse(QPointF(fx + 32, cy + 8), 2.2, 2.2)

        # Sand floor
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#e9d5a3"))
        sand = QPainterPath()
        sand.moveTo(0, h)
        sand.lineTo(0, h - 26)
        sand.quadTo(w * 0.5, h - 42, w, h - 26)
        sand.lineTo(w, h)
        sand.closeSubpath()
        p.drawPath(sand)

        # Swaying plants
        for px, height, delay in ((26, 86, 0.0), (w - 34, 68, -1.4)):
            sway = math.sin(self._tick * 2.1 + delay) * 7
            p.setPen(QPen(QColor("#3f826b"), 7, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(px, h - 24), QPointF(px + sway, h - 24 - height))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#55a078"))
            p.drawEllipse(QRectF(px - 20 + sway * 0.5, h - 24 - height * 0.68, 24, 9))
            p.drawEllipse(QRectF(px + 2 + sway * 0.7, h - 24 - height * 0.44, 24, 9))

        # Caption glass badge
        badge_rect = QRectF(16, 16, min(275, w - 32), 48)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 200))
        p.drawRoundedRect(badge_rect, 11, 11)
        p.setPen(QColor("#174231"))
        p.setFont(QFont("Segoe UI", 10, QFont.Bold))
        p.drawText(QRectF(26, 21, badge_rect.width() - 20, 20), Qt.AlignLeft | Qt.AlignVCenter, "Today's aquarium")
        p.setPen(QColor("#557067"))
        p.setFont(QFont("Segoe UI", 8))
        p.drawText(QRectF(26, 40, badge_rect.width() - 20, 18), Qt.AlignLeft | Qt.AlignVCenter, self._caption)


class MonthlyBarChartWidget(QWidget):
    """Custom-painted monthly activity bar chart."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._daily: list[int] = [0] * 30
        self.setMinimumHeight(215)

    def set_data(self, daily: list[int]) -> None:
        self._daily = list(daily or [0])
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        h = self.height()
        n = max(1, len(self._daily))
        max_val = max(self._daily) if self._daily else 1
        max_val = max(max_val, 1)

        chart_bottom = h - 24
        chart_top = 12
        chart_h = max(20, chart_bottom - chart_top)

        p.setPen(QPen(QColor("#e4e9e4"), 1))
        p.drawLine(4, chart_bottom, w - 4, chart_bottom)

        slot_w = (w - 8) / n
        bar_w = min(16.0, max(4.0, slot_w * 0.65))

        for i, count in enumerate(self._daily):
            bh = max(4.0, (count / max_val) * chart_h)
            bx = 4 + i * slot_w + (slot_w - bar_w) / 2
            by = chart_bottom - bh

            grad = QLinearGradient(bx, by, bx, chart_bottom)
            grad.setColorAt(0.0, QColor("#8bc3a2"))
            grad.setColorAt(1.0, QColor("#255d46"))
            p.setPen(Qt.NoPen)
            p.setBrush(grad)
            p.drawRoundedRect(QRectF(bx, by, bar_w, bh), 4, 4)

            if (i + 1) % 5 == 0:
                p.setPen(QColor("#9ba39d"))
                p.setFont(QFont("Segoe UI", 8))
                p.drawText(QRectF(4 + i * slot_w - 6, chart_bottom + 4, slot_w + 12, 16), Qt.AlignCenter, str(i + 1))


class HistoryBarChartWidget(QWidget):
    """Interactive day-by-day history chart with clickable bars."""

    day_selected = Signal(int)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._daily: list[int] = [0] * 30
        self._total_habits = 8
        self._selected_day = 1
        self.setMinimumHeight(250)
        self.setCursor(Qt.PointingHandCursor)

    def set_data(self, daily: list[int], total_habits: int, selected_day: int) -> None:
        self._daily = list(daily or [0])
        self._total_habits = max(1, int(total_habits))
        self._selected_day = max(1, min(len(self._daily), int(selected_day)))
        self.update()

    def mousePressEvent(self, event) -> None:
        n = len(self._daily)
        if n <= 0:
            return
        w = max(1, self.width() - 16)
        idx = int(((event.position().x() - 8) / w) * n)
        idx = max(0, min(n - 1, idx))
        self._selected_day = idx + 1
        self.update()
        self.day_selected.emit(self._selected_day)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        h = self.height()
        n = max(1, len(self._daily))

        chart_bottom = h - 26
        chart_top = 16
        chart_h = max(20, chart_bottom - chart_top)

        p.setPen(QPen(QColor("#e4e9e4"), 1))
        p.drawLine(8, chart_bottom, w - 8, chart_bottom)

        slot_w = (w - 16) / n
        bar_w = min(22.0, max(6.0, slot_w * 0.65))

        for i, count in enumerate(self._daily):
            day = i + 1
            bh = 5.0 if count == 0 else max(8.0, (count / self._total_habits) * chart_h)
            bx = 8 + i * slot_w + (slot_w - bar_w) / 2
            by = chart_bottom - bh

            grad = QLinearGradient(bx, by, bx, chart_bottom)
            grad.setColorAt(0.0, QColor("#9ec8b0"))
            grad.setColorAt(1.0, QColor("#255d46"))

            if day == self._selected_day:
                p.setPen(QPen(QColor("#dff2b4"), 3))
            else:
                p.setPen(Qt.NoPen)
            p.setBrush(grad)
            p.drawRoundedRect(QRectF(bx, by, bar_w, bh), 5, 5)

            p.setPen(QColor("#173e2f") if day == self._selected_day else QColor("#78817b"))
            p.setFont(QFont("Segoe UI", 8, QFont.Bold if day == self._selected_day else QFont.Normal))
            p.drawText(QRectF(8 + i * slot_w - 4, chart_bottom + 4, slot_w + 8, 18), Qt.AlignCenter, str(day))


def _format_duration_compact(minutes: float) -> str:
    mins = max(0.0, float(minutes or 0.0))
    if mins >= 60.0:
        hrs = int(mins // 60)
        rem = int(round(mins % 60))
        return f"{hrs}h {rem}m"
    return f"{mins:.1f}m" if mins < 10 else f"{round(mins)}m"


class ScreenTimePieWidget(QWidget):
    """Interactive clickable QPainter pie/donut chart distributing screen time across categories or apps."""

    slice_clicked = Signal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._slices: list[dict] = []  # [{"key": str, "label": str, "minutes": float, "color": str}]
        self._selected_key: str | None = None
        self._hover_key: str | None = None
        self._computed_angles: list[tuple[str, float, float]] = []  # (key, start_deg_ccw, span_deg_ccw)
        self.setMinimumSize(270, 270)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)

    def set_slices(self, slices: list[dict], selected_key: str | None = None) -> None:
        self._slices = [s for s in (slices or []) if float(s.get("minutes") or 0.0) > 0]
        if selected_key and any(s["key"] == selected_key for s in self._slices):
            self._selected_key = selected_key
        elif self._slices and (not self._selected_key or not any(s["key"] == self._selected_key for s in self._slices)):
            self._selected_key = self._slices[0]["key"]
        elif not self._slices:
            self._selected_key = None
        self.update()

    def selected_key(self) -> str | None:
        return self._selected_key

    def _hit_test(self, pos: QPointF) -> str | None:
        if not self._computed_angles:
            return None
        cx = self.width() / 2.0
        cy = self.height() / 2.0
        dx = pos.x() - cx
        dy = cy - pos.y()  # Qt angles go counter-clockwise from 3 o'clock (0 deg)
        dist = math.hypot(dx, dy)
        radius = min(self.width(), self.height()) * 0.42
        inner_r = radius * 0.48
        if dist < inner_r or dist > radius + 12:
            return None
        ang = (math.degrees(math.atan2(dy, dx)) + 360.0) % 360.0
        for key, start_deg, span_deg in self._computed_angles:
            # Angles start at 90 and sweep clockwise (negative span)
            end_deg = start_deg - span_deg
            # Check clockwise inclusion from start_deg down to end_deg
            rel = (start_deg - ang) % 360.0
            if 0.0 <= rel <= span_deg + 0.01:
                return key
        return None

    def mouseMoveEvent(self, event) -> None:
        hit = self._hit_test(event.position())
        if hit != self._hover_key:
            self._hover_key = hit
            if hit:
                total = sum(float(s["minutes"]) for s in self._slices) or 1.0
                match = next((s for s in self._slices if s["key"] == hit), None)
                if match:
                    pct = round((float(match["minutes"]) / total) * 100)
                    self.setToolTip(f"{match['label']}: {_format_duration_compact(match['minutes'])} ({pct}%) — click for details")
            else:
                self.setToolTip("")
            self.update()

    def mousePressEvent(self, event) -> None:
        hit = self._hit_test(event.position())
        if hit:
            self._selected_key = hit
            self.update()
            self.slice_clicked.emit(hit)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        h = self.height()
        cx = w / 2.0
        cy = h / 2.0
        radius = min(w, h) * 0.40
        inner_r = radius * 0.50

        self._computed_angles = []
        total = sum(float(s["minutes"]) for s in self._slices)

        if total <= 0:
            p.setPen(QPen(QColor("#e4e9e4"), 16))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(cx, cy), radius * 0.78, radius * 0.78)
            p.setPen(QColor("#78817b"))
            p.setFont(QFont("Segoe UI", 10, QFont.Bold))
            p.drawText(self.rect(), Qt.AlignCenter, "No usage data")
            return

        start_deg = 90.0
        for s in self._slices:
            mins = float(s["minutes"])
            span_deg = (mins / total) * 360.0
            key = s["key"]
            self._computed_angles.append((key, start_deg, span_deg))

            is_sel = key == self._selected_key
            is_hov = key == self._hover_key
            mid_rad = math.radians(start_deg - span_deg / 2.0)
            offset = 9.0 if is_sel else (4.0 if is_hov else 0.0)
            ox = cx + math.cos(mid_rad) * offset
            oy = cy - math.sin(mid_rad) * offset

            rect = QRectF(ox - radius, oy - radius, radius * 2.0, radius * 2.0)
            p.setBrush(QColor(s["color"]))
            p.setPen(QPen(QColor("#173e2f"), 2.5) if is_sel else QPen(QColor("#ffffff"), 2.0))
            p.drawPie(rect, int(round(start_deg * 16)), -int(round(span_deg * 16)))

            # Slice percentage label when wide enough
            if span_deg >= 24.0:
                lbl_r = radius * 0.74
                lx = ox + math.cos(mid_rad) * lbl_r
                ly = oy - math.sin(mid_rad) * lbl_r
                pct = round((mins / total) * 100)
                p.setPen(QColor("#ffffff"))
                p.setFont(QFont("Segoe UI", 9, QFont.Bold))
                p.drawText(QRectF(lx - 22, ly - 10, 44, 20), Qt.AlignCenter, f"{pct}%")

            start_deg -= span_deg

        # White donut hole
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QPointF(cx, cy), inner_r, inner_r)

        p.setPen(QColor("#1d2822"))
        p.setFont(QFont("Segoe UI", 15, QFont.Bold))
        p.drawText(QRectF(cx - inner_r, cy - 22, inner_r * 2, 26), Qt.AlignCenter, _format_duration_compact(total))
        p.setPen(QColor("#78817b"))
        p.setFont(QFont("Segoe UI", 8))
        p.drawText(QRectF(cx - inner_r, cy + 4, inner_r * 2, 18), Qt.AlignCenter, "Total screen time")


class StackedTelemetryBarWidget(QWidget):
    """Clickable multi-day stacked bar chart showing Gaming / Focus / Other minutes."""

    date_clicked = Signal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._items: list[dict] = []  # [{"date": YYYY-MM-DD, "label": str, "gaming": m, "focus": m, "other": m}]
        self._selected_date: str | None = None
        self.setMinimumHeight(185)
        self.setCursor(Qt.PointingHandCursor)

    def set_days(self, items: list[dict], selected_date: str | None = None) -> None:
        self._items = list(items or [])
        self._selected_date = selected_date
        self.update()

    def mousePressEvent(self, event) -> None:
        if not self._items:
            return
        w = max(1, self.width() - 16)
        idx = int(((event.position().x() - 8) / w) * len(self._items))
        idx = max(0, min(len(self._items) - 1, idx))
        self._selected_date = self._items[idx]["date"]
        self.update()
        self.date_clicked.emit(self._selected_date)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        h = self.height()
        n = max(1, len(self._items))
        chart_bottom = h - 26
        chart_top = 14
        chart_h = max(20, chart_bottom - chart_top)

        p.setPen(QPen(QColor("#e4e9e4"), 1))
        p.drawLine(8, chart_bottom, w - 8, chart_bottom)

        if not self._items:
            p.setPen(QColor("#78817b"))
            p.drawText(self.rect(), Qt.AlignCenter, "No multi-day history yet")
            return

        max_total = max((it["gaming"] + it["focus"] + it["other"] for it in self._items), default=1.0)
        max_total = max(max_total, 1.0)
        slot_w = (w - 16) / n
        bar_w = min(28.0, max(10.0, slot_w * 0.58))

        for i, it in enumerate(self._items):
            bx = 8 + i * slot_w + (slot_w - bar_w) / 2
            cur_y = float(chart_bottom)
            for key, color in (("focus", "#255d46"), ("gaming", "#e07a5f"), ("other", "#5d8fcb")):
                val = float(it.get(key) or 0.0)
                if val <= 0:
                    continue
                seg_h = max(3.0, (val / max_total) * chart_h)
                cur_y -= seg_h
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(color))
                p.drawRoundedRect(QRectF(bx, cur_y, bar_w, seg_h), 3, 3)

            if it["date"] == self._selected_date:
                total_h = max(6.0, chart_bottom - cur_y)
                p.setPen(QPen(QColor("#173e2f"), 2))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(QRectF(bx - 2, chart_bottom - total_h - 2, bar_w + 4, total_h + 4), 4, 4)

            p.setPen(QColor("#173e2f") if it["date"] == self._selected_date else QColor("#78817b"))
            p.setFont(QFont("Segoe UI", 8, QFont.Bold if it["date"] == self._selected_date else QFont.Normal))
            p.drawText(QRectF(8 + i * slot_w - 4, chart_bottom + 4, slot_w + 8, 18), Qt.AlignCenter, it["label"])


class HabitHeatStripWidget(QWidget):
    """31-day horizontal pill strip visualizing completed vs missed days for a habit."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._days: list[bool] = []
        self.setFixedHeight(36)

    def set_days(self, days: list[bool]) -> None:
        self._days = list(days or [])
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self._days:
            return
        n = len(self._days)
        w = self.width()
        gap = 4.0
        cell_w = max(8.0, (w - gap * (n - 1)) / n)
        for i, done in enumerate(self._days):
            x = i * (cell_w + gap)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#255d46") if done else QColor("#e8ede9"))
            p.drawRoundedRect(QRectF(x, 2, cell_w, 16), 4, 4)
            if (i + 1) % 5 == 0 or i == 0 or i == n - 1:
                p.setPen(QColor("#78817b"))
                p.setFont(QFont("Segoe UI", 7))
                p.drawText(QRectF(x - 4, 20, cell_w + 8, 14), Qt.AlignCenter, str(i + 1))

