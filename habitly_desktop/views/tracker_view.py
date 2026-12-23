"""Native Habitly Pro Descriptive Habit Tracker Matrix & Analytics View."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from habitly_desktop.store import HabitlyStore, MONTHS, format_rule_badge
from habitly_desktop.theme import HabitCheckWidget, HabitHeatStripWidget


class TrackerView(QScrollArea):
    """Descriptive habit analytics + interactive monthly habit grid."""

    cell_toggled = Signal(int, int, bool)
    period_changed = Signal()

    def __init__(self, store: HabitlyStore, parent: QWidget | None = None):
        super().__init__(parent)
        self.store = store
        self._building = False
        self._selected_habit_idx = 0

        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFrameShape(QFrame.NoFrame)

        content = QWidget()
        content.setObjectName("ScrollContent")
        self.setWidget(content)

        root = QVBoxLayout(content)
        root.setContentsMargins(0, 0, 8, 24)
        root.setSpacing(16)

        # Top Bar
        top = QHBoxLayout()
        title_col = QVBoxLayout()
        t_lbl = QLabel("Habit tracker")
        t_lbl.setObjectName("PageTitle")
        s_lbl = QLabel("Descriptive habit insights, streaks, weekday patterns, and daily matrix tracking.")
        s_lbl.setObjectName("CardSub")
        s_lbl.setWordWrap(True)
        title_col.addWidget(t_lbl)
        title_col.addWidget(s_lbl)
        top.addLayout(title_col, stretch=1)

        self._month_cb = QComboBox()
        for idx, m_name in enumerate(MONTHS, start=1):
            self._month_cb.addItem(m_name, idx)
        self._month_cb.currentIndexChanged.connect(self._on_selector_changed)

        self._year_cb = QComboBox()
        cur_y = date.today().year
        for y in range(cur_y - 2, cur_y + 3):
            self._year_cb.addItem(str(y), y)
        self._year_cb.currentIndexChanged.connect(self._on_selector_changed)

        today_btn = QPushButton("Today")
        today_btn.setObjectName("PrimaryBtn")
        today_btn.clicked.connect(self._jump_today)

        top.addWidget(self._month_cb)
        top.addWidget(self._year_cb)
        top.addWidget(today_btn)
        root.addLayout(top)

        # Descriptive Habit Analytics Strip (4 Cards)
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        self._kpi_consistency, self._kpi_consistency_sub, c1 = self._make_stat_card("MONTHLY CONSISTENCY", "📊", "#dce9fa")
        self._kpi_best, self._kpi_best_sub, c2 = self._make_stat_card("STRONGEST HABIT", "★", "#dff2b4")
        self._kpi_attention, self._kpi_attention_sub, c3 = self._make_stat_card("NEEDS ATTENTION", "⚑", "#f5dce8")
        self._kpi_perfect, self._kpi_perfect_sub, c4 = self._make_stat_card("PERFECT DAYS", "✓", "#faedc5")
        for c in (c1, c2, c3, c4):
            kpi_row.addWidget(c, stretch=1)
        root.addLayout(kpi_row)

        # Matrix Table Card
        card = QFrame()
        card.setObjectName("Card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 14, 14, 14)
        cl.setSpacing(8)
        m_hint = QLabel("Monthly Habit Matrix — click any habit name row below to inspect its streak & weekday breakdown.")
        m_hint.setObjectName("CardSub")
        cl.addWidget(m_hint)

        self._table = QTableWidget()
        self._table.setObjectName("TrackerTable")
        self._table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self._table.setSelectionMode(QAbstractItemView.NoSelection)
        self._table.verticalHeader().setVisible(False)
        self._table.horizontalHeader().setDefaultAlignment(Qt.AlignCenter)
        self._table.horizontalHeader().setFixedHeight(44)
        self._table.setMinimumHeight(140)
        self._table.cellClicked.connect(self._on_table_cell_clicked)
        cl.addWidget(self._table)
        root.addWidget(card)

        # Descriptive Per-Habit Deep Dive Card
        detail_card = QFrame()
        detail_card.setObjectName("Card")
        dl = QVBoxLayout(detail_card)
        dl.setContentsMargins(20, 18, 20, 18)
        dl.setSpacing(12)

        d_head = QHBoxLayout()
        dh_col = QVBoxLayout()
        dh_t = QLabel("Habit Deep-Dive & Descriptive Analytics")
        dh_t.setObjectName("CardTitle")
        self._dh_rule_lbl = QLabel("Rule: Manual tracking")
        self._dh_rule_lbl.setObjectName("CardSub")
        dh_col.addWidget(dh_t)
        dh_col.addWidget(self._dh_rule_lbl)
        d_head.addLayout(dh_col, stretch=1)

        self._habit_select = QComboBox()
        self._habit_select.currentIndexChanged.connect(self._on_habit_picked)
        d_head.addWidget(self._habit_select)
        dl.addLayout(d_head)

        sub_row = QHBoxLayout()
        sub_row.setSpacing(12)
        self._d_cur_streak, s1 = self._make_mini_stat("ACTIVE STREAK")
        self._d_best_streak, s2 = self._make_mini_stat("BEST THIS MONTH")
        self._d_weekday, s3 = self._make_mini_stat("WEEKDAY RATE")
        self._d_weekend, s4 = self._make_mini_stat("WEEKEND RATE")
        self._d_total, s5 = self._make_mini_stat("TOTAL COMPLETED")
        for s in (s1, s2, s3, s4, s5):
            sub_row.addWidget(s, stretch=1)
        dl.addLayout(sub_row)

        strip_lbl = QLabel("31-DAY COMPLETION PATTERN")
        strip_lbl.setObjectName("StatLabel")
        dl.addWidget(strip_lbl)
        self._heat_strip = HabitHeatStripWidget()
        dl.addWidget(self._heat_strip)

        root.addWidget(detail_card)

    def _make_stat_card(self, title: str, icon: str, bg: str) -> tuple[QLabel, QLabel, QFrame]:
        card = QFrame()
        card.setObjectName("StatCard")
        l = QVBoxLayout(card)
        l.setContentsMargins(16, 14, 16, 14)
        l.setSpacing(6)
        top = QHBoxLayout()
        lbl = QLabel(title)
        lbl.setObjectName("StatLabel")
        badge = QLabel(icon)
        badge.setFixedSize(28, 28)
        badge.setAlignment(Qt.AlignCenter)
        badge.setStyleSheet(f"background-color: {bg}; border-radius: 9px; font-size: 13px;")
        top.addWidget(lbl)
        top.addStretch()
        top.addWidget(badge)
        val = QLabel("—")
        val.setStyleSheet("font-size: 20px; font-weight: 700; color: #1d2822;")
        sub = QLabel("")
        sub.setObjectName("StatSmall")
        sub.setWordWrap(True)
        l.addLayout(top)
        l.addWidget(val)
        l.addWidget(sub)
        return val, sub, card

    def _make_mini_stat(self, label: str) -> tuple[QLabel, QFrame]:
        card = QFrame()
        card.setObjectName("SubCard")
        l = QVBoxLayout(card)
        l.setContentsMargins(12, 10, 12, 10)
        l.setSpacing(3)
        t = QLabel(label)
        t.setObjectName("StatLabel")
        v = QLabel("0")
        v.setStyleSheet("font-size: 18px; font-weight: 700; color: #173e2f;")
        l.addWidget(t)
        l.addWidget(v)
        return v, card

    def _on_selector_changed(self) -> None:
        if self._building:
            return
        self.store.selected_month = int(self._month_cb.currentData())
        self.store.selected_year = int(self._year_cb.currentData())
        self.refresh()
        self.period_changed.emit()

    def _jump_today(self) -> None:
        today = date.today()
        self.store.selected_month = today.month
        self.store.selected_year = today.year
        self.store.selected_history_day = today.day
        self.refresh()
        self.period_changed.emit()

    def _on_table_cell_clicked(self, row: int, _col: int) -> None:
        self._selected_habit_idx = row
        self._refresh_habit_deep_dive()

    def _on_habit_picked(self, idx: int) -> None:
        if self._building or idx < 0:
            return
        self._selected_habit_idx = idx
        self._refresh_habit_deep_dive()

    def refresh(self) -> None:
        self._building = True
        try:
            m_idx = self._month_cb.findData(self.store.selected_month)
            if m_idx >= 0:
                self._month_cb.setCurrentIndex(m_idx)
            y_idx = self._year_cb.findData(self.store.selected_year)
            if y_idx >= 0:
                self._year_cb.setCurrentIndex(y_idx)

            today = date.today()
            days = self.store.days_in_month(self.store.selected_year, self.store.selected_month)
            configs = self.store.state["habitConfigs"]
            stats = self.store.selected_stats()
            n_hab = max(1, len(configs))

            # Descriptive Summary Cards
            total_slots = days * len(configs)
            consistency = round((stats["done"] / total_slots) * 100) if total_slots else 0
            self._kpi_consistency.setText(f"{consistency}%")
            self._kpi_consistency_sub.setText(f"{stats['done']} of {total_slots} total checkmarks")

            if configs:
                best_i = max(range(len(configs)), key=lambda i: stats["perHabit"][i])
                worst_i = min(range(len(configs)), key=lambda i: stats["perHabit"][i])
                best_pct = round((stats["perHabit"][best_i] / days) * 100) if days else 0
                worst_pct = round((stats["perHabit"][worst_i] / days) * 100) if days else 0
                self._kpi_best.setText(configs[best_i]["name"][:22])
                self._kpi_best_sub.setText(f"{best_pct}% completion ({stats['perHabit'][best_i]}/{days} days)")
                self._kpi_attention.setText(configs[worst_i]["name"][:22])
                self._kpi_attention_sub.setText(f"{worst_pct}% completion ({days - stats['perHabit'][worst_i]} days missed)")
            perfect_days = sum(1 for c in stats["daily"] if c >= n_hab)
            self._kpi_perfect.setText(f"{perfect_days} days")
            self._kpi_perfect_sub.setText(f"Best active streak: {self.store.best_streak()} days")

            # Matrix Table
            self._table.clear()
            self._table.setRowCount(len(configs))
            self._table.setColumnCount(days + 2)
            headers = ["Habit"] + [str(d) for d in range(1, days + 1)] + ["Month"]
            self._table.setHorizontalHeaderLabels(headers)

            hh = self._table.horizontalHeader()
            hh.setSectionResizeMode(0, QHeaderView.Fixed)
            self._table.setColumnWidth(0, 210)
            for d in range(1, days + 1):
                hh.setSectionResizeMode(d, QHeaderView.Fixed)
                self._table.setColumnWidth(d, 34)
                d_obj = date(self.store.selected_year, self.store.selected_month, d)
                col_locked = self.store.is_day_locked(self.store.selected_year, self.store.selected_month, d)
                item = self._table.horizontalHeaderItem(d)
                if col_locked:
                    item.setToolTip("Locked — cannot be edited (auto-locked after 1 extra day or manually locked)")
                    item.setText(f"{d}🔒")
                if d_obj == today:
                    item.setBackground(QColor("#e7f3df"))
                    item.setForeground(QColor("#173e2f"))
                elif col_locked:
                    item.setBackground(QColor("#f0f2f0"))
                    item.setForeground(QColor("#78817b"))
                elif d_obj.weekday() >= 5:
                    item.setBackground(QColor("#faf8f5"))

            hh.setSectionResizeMode(days + 1, QHeaderView.Fixed)
            self._table.setColumnWidth(days + 1, 68)

            for r, habit in enumerate(configs):
                self._table.setRowHeight(r, 44)
                name_item = QTableWidgetItem(habit["name"])
                name_item.setFlags(Qt.ItemIsEnabled)
                self._table.setItem(r, 0, name_item)

                for d in range(1, days + 1):
                    d_obj = date(self.store.selected_year, self.store.selected_month, d)
                    col_locked = self.store.is_day_locked(self.store.selected_year, self.store.selected_month, d)
                    cell = QWidget()
                    if col_locked and d_obj != today:
                        bg = "#f2f4f2"
                    else:
                        bg = "#e7f3df" if d_obj == today else ("#faf8f5" if d_obj.weekday() >= 5 else "#ffffff")
                    cell.setStyleSheet(f"background-color: {bg};")
                    cl = QHBoxLayout(cell)
                    cl.setContentsMargins(0, 0, 0, 0)
                    cl.setAlignment(Qt.AlignCenter)
                    cb = HabitCheckWidget(size=22)
                    cb.setChecked(self.store.get_value(self.store.selected_year, self.store.selected_month, r, d))
                    cb.setEnabled(not col_locked)
                    if col_locked:
                        cb.setToolTip("Locked day — cannot be edited")
                    else:
                        cb.toggled.connect(lambda checked, h_i=r, day_i=d: self.cell_toggled.emit(h_i, day_i, checked))
                    cl.addWidget(cb)
                    self._table.setCellWidget(r, d, cell)

                rate = round((stats["perHabit"][r] / days) * 100) if days else 0
                rate_item = QTableWidgetItem(f"{rate}%")
                rate_item.setTextAlignment(Qt.AlignCenter)
                rate_item.setForeground(QColor("#255d46"))
                self._table.setItem(r, days + 1, rate_item)

            header_h = max(44, self._table.horizontalHeader().height() or 44)
            rows_h = sum(self._table.rowHeight(r) for r in range(len(configs)))
            self._table.setFixedHeight(min(540, max(120, header_h + rows_h + 18)))

            # Habit Selector for Deep Dive
            self._habit_select.clear()
            for h in configs:
                self._habit_select.addItem(h["name"])
            if self._selected_habit_idx >= len(configs):
                self._selected_habit_idx = 0
            self._habit_select.setCurrentIndex(self._selected_habit_idx)
        finally:
            self._building = False

        self._refresh_habit_deep_dive()

    def _refresh_habit_deep_dive(self) -> None:
        configs = self.store.state["habitConfigs"]
        if not configs:
            return
        idx = max(0, min(len(configs) - 1, self._selected_habit_idx))
        if self._habit_select.currentIndex() != idx:
            self._habit_select.blockSignals(True)
            self._habit_select.setCurrentIndex(idx)
            self._habit_select.blockSignals(False)

        habit = configs[idx]
        badge = format_rule_badge(habit.get("rule"))
        self._dh_rule_lbl.setText(
            f"Auto-Rule: {badge} (synced with Smart-RPC)" if badge else "Rule: Manual daily check-in"
        )

        d_stats = self.store.habit_descriptive_stats(idx)
        self._d_cur_streak.setText(f"{d_stats['activeStreak']} days")
        self._d_best_streak.setText(f"{d_stats['bestStreak']} days")
        self._d_weekday.setText(f"{d_stats['weekdayPct']}%")
        self._d_weekend.setText(f"{d_stats['weekendPct']}%")
        self._d_total.setText(f"{d_stats['doneCount']}/{d_stats['days']} ({d_stats['pct']}%)")
        self._heat_strip.set_days(d_stats["doneDays"])
