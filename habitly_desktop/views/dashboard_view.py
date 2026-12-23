"""Native Habitly Pro Dashboard View."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from habitly_desktop.store import HabitlyStore, MONTHS, format_rule_badge
from habitly_desktop.theme import (
    AquariumWidget,
    DonutWidget,
    HabitCheckWidget,
    HistoryBarChartWidget,
    MonthlyBarChartWidget,
)


def _clear_layout(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w is not None:
            w.deleteLater()
        elif item.layout() is not None:
            _clear_layout(item.layout())


def _format_mins(mins: float) -> str:
    val = float(mins or 0.0)
    return f"{round(val)}m" if val >= 100 else f"{val:.1f}m"


class DashboardView(QScrollArea):
    """Scrollable native Dashboard matching Habitly Pro's web layout."""

    habit_toggled = Signal(int, bool)
    history_day_clicked = Signal(int)
    lock_day_requested = Signal()

    def __init__(self, store: HabitlyStore, parent: QWidget | None = None):
        super().__init__(parent)
        self.store = store
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFrameShape(QFrame.NoFrame)

        content = QWidget()
        content.setObjectName("ScrollContent")
        self.setWidget(content)

        root = QVBoxLayout(content)
        root.setContentsMargins(0, 0, 8, 24)
        root.setSpacing(18)

        # Hero Banner
        hero = QFrame()
        hero.setObjectName("HeroCard")
        hl = QVBoxLayout(hero)
        hl.setContentsMargins(32, 28, 32, 26)
        hl.setSpacing(8)
        h_eyebrow = QLabel("YOUR HABIT ECOSYSTEM")
        h_eyebrow.setStyleSheet("color: #b8d4c4; font-size: 11px; font-weight: 700; letter-spacing: 1px;")
        h_title = QLabel("See your day, week and month in one calm place.")
        h_title.setObjectName("HeroTitle")
        h_title.setWordWrap(True)
        h_sub_row = QHBoxLayout()
        h_sub_row.setSpacing(16)
        h_sub = QLabel("Three different time scales. One less excuse for pretending you forgot what you were supposed to do.")
        h_sub.setObjectName("HeroSub")
        h_sub.setWordWrap(True)
        self._month_badge = QLabel("")
        self._month_badge.setObjectName("MonthBadge")
        self._month_badge.setSizePolicy(self._month_badge.sizePolicy().horizontalPolicy(), self._month_badge.sizePolicy().verticalPolicy())
        h_sub_row.addWidget(h_sub, stretch=1)
        h_sub_row.addWidget(self._month_badge, 0, Qt.AlignRight | Qt.AlignBottom)
        hl.addWidget(h_eyebrow)
        hl.addWidget(h_title)
        hl.addLayout(h_sub_row)
        root.addWidget(hero)

        # 4 KPI Stat Cards
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)
        self._kpi_done, k1 = self._make_kpi("COMPLETED", "✓", "#dce9fa", "checkmarks this month")
        self._kpi_due, k2 = self._make_kpi("DUE TODAY", "◷", "#f5dce8", "habits still swimming around")
        self._kpi_streak, k3 = self._make_kpi("BEST STREAK", "⚡", "#dff2b4", "consecutive active days")
        self._kpi_week, k4 = self._make_kpi("THIS WEEK", "↗", "#faedc5", "weekly completion rate")
        for card in (k1, k2, k3, k4):
            kpi_row.addWidget(card, stretch=1)
        root.addLayout(kpi_row)

        # Donuts + Monthly Activity Chart
        mid_row = QHBoxLayout()
        mid_row.setSpacing(16)

        donuts_card = QFrame()
        donuts_card.setObjectName("Card")
        dl = QVBoxLayout(donuts_card)
        dl.setContentsMargins(20, 18, 20, 18)
        dl.setSpacing(14)
        dl.addWidget(self._card_header("Progress at every scale", "Daily, weekly and monthly completion"))

        donuts_grid = QHBoxLayout()
        donuts_grid.setSpacing(12)
        self._daily_donut, self._daily_note, dc1 = self._make_donut_card("Today", "#5d8fcb")
        self._weekly_donut, self._weekly_note, dc2 = self._make_donut_card("This week", "#d47da6")
        self._monthly_donut, self._monthly_note, dc3 = self._make_donut_card("This month", "#255d46")
        for dc in (dc1, dc2, dc3):
            donuts_grid.addWidget(dc, stretch=1)
        dl.addLayout(donuts_grid)
        mid_row.addWidget(donuts_card, stretch=3)

        chart_card = QFrame()
        chart_card.setObjectName("Card")
        cl = QVBoxLayout(chart_card)
        cl.setContentsMargins(20, 18, 20, 18)
        cl.setSpacing(12)
        cl.addWidget(self._card_header("Monthly activity", "Completed habits each day"))
        self._monthly_chart = MonthlyBarChartWidget()
        cl.addWidget(self._monthly_chart)
        mid_row.addWidget(chart_card, stretch=2)
        root.addLayout(mid_row)

        # Due Today + Animated Aquarium
        today_row = QHBoxLayout()
        today_row.setSpacing(16)

        due_card = QFrame()
        due_card.setObjectName("Card")
        duel = QVBoxLayout(due_card)
        duel.setContentsMargins(20, 18, 20, 18)
        duel.setSpacing(12)
        due_head = QHBoxLayout()
        due_head.addWidget(self._card_header("Due today", "The things Future You is quietly hoping Present You handles."), stretch=1)
        self._lock_day_btn = QPushButton("🔒 Lock the day")
        self._lock_day_btn.setObjectName("PrimaryBtn")
        self._lock_day_btn.setCursor(Qt.PointingHandCursor)
        self._lock_day_btn.clicked.connect(self.lock_day_requested.emit)
        due_head.addWidget(self._lock_day_btn, 0, Qt.AlignTop)
        duel.addLayout(due_head)

        self._day_locked_banner = QLabel("")
        self._day_locked_banner.setWordWrap(True)
        self._day_locked_banner.setStyleSheet(
            "background-color: #eef6f0; border: 1px solid #cce0d1; color: #173e2f;"
            "border-radius: 12px; padding: 10px 13px; font-size: 12px; font-weight: 600;"
        )
        self._day_locked_banner.setVisible(False)
        duel.addWidget(self._day_locked_banner)

        self._due_list_layout = QVBoxLayout()
        self._due_list_layout.setSpacing(8)
        duel.addLayout(self._due_list_layout)
        duel.addStretch()
        today_row.addWidget(due_card, stretch=11)

        self._aquarium = AquariumWidget()
        today_row.addWidget(self._aquarium, stretch=9, alignment=Qt.AlignTop)
        root.addLayout(today_row)

        # Smart-RPC Desktop & Gaming Telemetry Card
        tel_card = QFrame()
        tel_card.setObjectName("Card")
        tl = QVBoxLayout(tel_card)
        tl.setContentsMargins(20, 18, 20, 18)
        tl.setSpacing(14)

        tel_head = QHBoxLayout()
        self._tel_title_lbl = self._card_header(
            "Desktop & Gaming Telemetry (Smart-RPC)",
            "Whole-day desktop & gaming activity persisted locally & synced every 30 seconds.",
        )
        sub_labels = self._tel_title_lbl.findChildren(QLabel)
        self._tel_sub_lbl = sub_labels[1] if len(sub_labels) > 1 else None
        self._tel_pill = QLabel("Waiting for Smart-RPC")
        self._tel_pill.setObjectName("TelemetryPill")
        tel_head.addWidget(self._tel_title_lbl, stretch=1)
        tel_head.addWidget(self._tel_pill)
        tl.addLayout(tel_head)

        tel_grid = QHBoxLayout()
        tel_grid.setSpacing(12)
        self._tel_gaming_lbl, tm1 = self._make_tel_metric("GAMING MINS", "Today's detected gaming")
        self._tel_focus_lbl, tm2 = self._make_tel_metric("FOCUS MINS", "IDEs, Blender & deep work")
        self._tel_other_lbl, tm3 = self._make_tel_metric("OTHER / MEDIA", "Browsers, Spotify & general")
        tel_grid.addWidget(tm1, stretch=1)
        tel_grid.addWidget(tm2, stretch=1)
        tel_grid.addWidget(tm3, stretch=1)

        apps_box = QFrame()
        apps_box.setObjectName("SubCard")
        abl = QVBoxLayout(apps_box)
        abl.setContentsMargins(14, 12, 14, 12)
        abl.setSpacing(8)
        apps_hdr = QLabel("TOP ACTIVE APPS TODAY")
        apps_hdr.setObjectName("StatLabel")
        abl.addWidget(apps_hdr)
        self._tel_apps_layout = QVBoxLayout()
        self._tel_apps_layout.setSpacing(6)
        abl.addLayout(self._tel_apps_layout)
        abl.addStretch()
        tel_grid.addWidget(apps_box, stretch=2)
        tl.addLayout(tel_grid)

        self._tel_live_fg = QLabel("Active window: Detecting…")
        self._tel_live_fg.setObjectName("CardSub")
        tl.addWidget(self._tel_live_fg)
        root.addWidget(tel_card)

        # Habit Performance & Top Habits
        perf_row = QHBoxLayout()
        perf_row.setSpacing(16)

        perf_card = QFrame()
        perf_card.setObjectName("Card")
        pl = QVBoxLayout(perf_card)
        pl.setContentsMargins(20, 18, 20, 18)
        pl.setSpacing(12)
        pl.addWidget(self._card_header("Habit performance", "Your most consistent habits"))
        self._perf_layout = QVBoxLayout()
        self._perf_layout.setSpacing(10)
        pl.addLayout(self._perf_layout)
        pl.addStretch()

        top_card = QFrame()
        top_card.setObjectName("Card")
        tpl = QVBoxLayout(top_card)
        tpl.setContentsMargins(20, 18, 20, 18)
        tpl.setSpacing(12)
        tpl.addWidget(self._card_header("Top habits", "The current overachievers"))
        self._top_layout = QVBoxLayout()
        self._top_layout.setSpacing(10)
        tpl.addLayout(self._top_layout)
        tpl.addStretch()

        perf_row.addWidget(perf_card, stretch=3)
        perf_row.addWidget(top_card, stretch=2)
        root.addLayout(perf_row)

        # Day-by-Day Month History Card
        hist_card = QFrame()
        hist_card.setObjectName("Card")
        hsl = QVBoxLayout(hist_card)
        hsl.setContentsMargins(22, 20, 22, 20)
        hsl.setSpacing(14)
        hist_head = QHBoxLayout()
        hist_head.addWidget(
            self._card_header(
                "Your month, day by day",
                "Each bar grows directly with the number of habits completed that day. Click a bar for the full record.",
            ),
            stretch=1,
        )
        self._hist_month_lbl = QLabel("")
        self._hist_month_lbl.setObjectName("CardSub")
        hist_head.addWidget(self._hist_month_lbl)
        hsl.addLayout(hist_head)

        self._history_chart = HistoryBarChartWidget()
        self._history_chart.day_selected.connect(self._on_history_day_clicked)
        hsl.addWidget(self._history_chart)

        self._day_details_box = QFrame()
        self._day_details_box.setObjectName("SubCard")
        ddl = QVBoxLayout(self._day_details_box)
        ddl.setContentsMargins(16, 14, 16, 14)
        ddl.setSpacing(10)

        dd_top = QHBoxLayout()
        dd_title_col = QVBoxLayout()
        self._dd_date_lbl = QLabel("")
        self._dd_date_lbl.setStyleSheet("font-size: 14px; font-weight: 700; color: #1d2822;")
        dd_sub = QLabel("A complete record of that day's routine.")
        dd_sub.setObjectName("CardSub")
        dd_title_col.addWidget(self._dd_date_lbl)
        dd_title_col.addWidget(dd_sub)
        self._dd_score_lbl = QLabel("")
        self._dd_score_lbl.setObjectName("MonthBadge")
        dd_top.addLayout(dd_title_col, stretch=1)
        dd_top.addWidget(self._dd_score_lbl)
        ddl.addLayout(dd_top)

        dd_cols = QGridLayout()
        dd_cols.setSpacing(16)
        comp_hdr = QLabel("✓ WHAT YOU COMPLETED")
        comp_hdr.setObjectName("StatLabel")
        miss_hdr = QLabel("○ WHAT YOU MISSED")
        miss_hdr.setObjectName("StatLabel")
        self._dd_completed_lbl = QLabel("")
        self._dd_completed_lbl.setWordWrap(True)
        self._dd_missed_lbl = QLabel("")
        self._dd_missed_lbl.setWordWrap(True)
        dd_cols.addWidget(comp_hdr, 0, 0)
        dd_cols.addWidget(miss_hdr, 0, 1)
        dd_cols.addWidget(self._dd_completed_lbl, 1, 0, Qt.AlignTop)
        dd_cols.addWidget(self._dd_missed_lbl, 1, 1, Qt.AlignTop)
        ddl.addLayout(dd_cols)

        self._dd_tel_strip = QLabel("")
        self._dd_tel_strip.setStyleSheet("color: #173e2f; font-size: 12px; padding-top: 6px;")
        self._dd_tel_strip.setVisible(False)
        ddl.addWidget(self._dd_tel_strip)

        hsl.addWidget(self._day_details_box)
        root.addWidget(hist_card)

    def _card_header(self, title: str, sub: str) -> QWidget:
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(0, 0, 0, 0)
        l.setSpacing(2)
        t = QLabel(title)
        t.setObjectName("CardTitle")
        s = QLabel(sub)
        s.setObjectName("CardSub")
        s.setWordWrap(True)
        l.addWidget(t)
        l.addWidget(s)
        return w

    def _make_kpi(self, title: str, icon: str, icon_bg: str, small: str) -> tuple[QLabel, QFrame]:
        card = QFrame()
        card.setObjectName("StatCard")
        l = QVBoxLayout(card)
        l.setContentsMargins(18, 16, 18, 16)
        l.setSpacing(8)
        top = QHBoxLayout()
        lbl = QLabel(title)
        lbl.setObjectName("StatLabel")
        badge = QLabel(icon)
        badge.setFixedSize(32, 32)
        badge.setAlignment(Qt.AlignCenter)
        badge.setStyleSheet(f"background-color: {icon_bg}; border-radius: 10px; font-size: 14px; color: #1d2822;")
        top.addWidget(lbl)
        top.addStretch()
        top.addWidget(badge)
        val = QLabel("0")
        val.setObjectName("StatBig")
        sm = QLabel(small)
        sm.setObjectName("StatSmall")
        l.addLayout(top)
        l.addWidget(val)
        l.addWidget(sm)
        return val, card

    def _make_donut_card(self, title: str, color: str) -> tuple[DonutWidget, QLabel, QFrame]:
        card = QFrame()
        card.setObjectName("SubCard")
        l = QVBoxLayout(card)
        l.setContentsMargins(12, 14, 12, 14)
        l.setSpacing(6)
        t = QLabel(title)
        t.setStyleSheet("font-size: 12px; font-weight: 700; color: #1d2822;")
        t.setAlignment(Qt.AlignCenter)
        donut = DonutWidget(ring_color=color)
        note = QLabel("0 of 0 completed")
        note.setObjectName("CardSub")
        note.setAlignment(Qt.AlignCenter)
        l.addWidget(t)
        l.addWidget(donut, alignment=Qt.AlignCenter)
        l.addWidget(note)
        return donut, note, card

    def _make_tel_metric(self, label: str, sub: str) -> tuple[QLabel, QFrame]:
        card = QFrame()
        card.setObjectName("SubCard")
        l = QVBoxLayout(card)
        l.setContentsMargins(14, 12, 14, 12)
        l.setSpacing(4)
        t = QLabel(label)
        t.setObjectName("StatLabel")
        val = QLabel("0.0m")
        val.setStyleSheet("font-size: 24px; font-weight: 700; color: #1d2822;")
        s = QLabel(sub)
        s.setObjectName("CardSub")
        l.addWidget(t)
        l.addWidget(val)
        l.addWidget(s)
        return val, card

    def _on_history_day_clicked(self, day: int) -> None:
        self.store.selected_history_day = day
        self.history_day_clicked.emit(day)
        self._render_day_details(day)

    def refresh(self, rpc_state: dict | None = None) -> None:
        today = date.today()
        s = self.store.selected_stats()
        day = self.store.current_day_stats()
        week = self.store.week_stats()
        configs = self.store.state["habitConfigs"]
        total_slots = s["days"] * len(configs)
        month_pct = (s["done"] / total_slots * 100.0) if total_slots else 0.0

        month_name = MONTHS[self.store.selected_month - 1]
        self._month_badge.setText(f"{month_name} {self.store.selected_year}")
        self._kpi_done.setText(str(s["done"]))
        self._kpi_due.setText(str(max(0, day["total"] - day["done"])))
        self._kpi_streak.setText(str(self.store.best_streak()))
        self._kpi_week.setText(f"{round(week['pct'])}%")

        self._daily_donut.set_pct(day["pct"])
        self._daily_note.setText(f"{day['done']} of {day['total']} completed")
        self._weekly_donut.set_pct(week["pct"])
        self._weekly_note.setText(f"{week['done']} of {week['total']} completed")
        self._monthly_donut.set_pct(month_pct)
        self._monthly_note.setText(f"{s['done']} of {total_slots} completed")

        self._monthly_chart.set_data(s["daily"])

        locked = self.store.is_day_locked(today.year, today.month, today.day)
        lock_info = self.store.get_lock_info(today.year, today.month, today.day)
        remaining = (
            int(lock_info.get("remaining", 0))
            if lock_info is not None
            else max(0, day["total"] - day["done"])
        )
        fish_word = "fish" if remaining == 1 else "fishes"

        if locked:
            self._lock_day_btn.setText("🔒 Day locked")
            self._lock_day_btn.setEnabled(False)
            self._lock_day_btn.setStyleSheet(
                "background-color: #eef2ee; color: #506058; border: 1px solid #e4e9e4;"
                "border-radius: 11px; padding: 9px 14px; font-weight: 700; font-size: 12px;"
            )
            self._day_locked_banner.setText(
                f"🔒 You are done for the day with {remaining} {fish_word} left in aquarium. "
                "Progress refreshes automatically tomorrow."
            )
            self._day_locked_banner.setVisible(True)
        else:
            self._lock_day_btn.setText("🔒 Lock the day")
            self._lock_day_btn.setEnabled(True)
            self._lock_day_btn.setStyleSheet("")
            self._day_locked_banner.setVisible(False)

        # Due today list
        _clear_layout(self._due_list_layout)
        for idx, habit in enumerate(configs):
            done = self.store.get_value(today.year, today.month, idx, today.day)
            row = QFrame()
            row.setObjectName("SubCard")
            if locked:
                row.setStyleSheet("background-color: #f6f8f6; border: 1px solid #e4e9e4; border-radius: 16px;")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(12, 9, 12, 9)
            rl.setSpacing(10)
            cb = HabitCheckWidget(size=20)
            cb.setChecked(done)
            cb.setEnabled(not locked)
            name_lbl = QLabel(habit["name"])
            name_lbl.setStyleSheet(
                "font-size: 12px; font-weight: 600; color: #78817b; text-decoration: line-through;"
                if done
                else ("font-size: 12px; font-weight: 600; color: #78817b;" if locked else "font-size: 12px; font-weight: 600; color: #1d2822;")
            )
            if not locked:
                cb.toggled.connect(lambda checked, i=idx: self.habit_toggled.emit(i, checked))
                name_lbl.setCursor(Qt.PointingHandCursor)
                name_lbl.mousePressEvent = lambda _e, w=cb: w.toggle()
            rl.addWidget(cb)
            rl.addWidget(name_lbl, stretch=1)

            badge = format_rule_badge(habit.get("rule"))
            if badge:
                b_lbl = QLabel(badge)
                b_lbl.setStyleSheet(
                    "background: #dff2b4; color: #173e2f; font-size: 10px; font-weight: 700;"
                    "border-radius: 9px; padding: 2px 8px;"
                )
                rl.addWidget(b_lbl)

            status_txt = ("Locked ✓" if done else "Locked") if locked else ("Done ✓" if done else "Due today")
            status_lbl = QLabel(status_txt)
            status_lbl.setObjectName("CardSub")
            rl.addWidget(status_lbl)
            self._due_list_layout.addWidget(row)

        if locked:
            self._aquarium.set_caption(
                f"You are done for the day with {remaining} {fish_word} left in aquarium."
            )
        else:
            self._aquarium.set_caption(
                f"{remaining} habit{'s' if remaining > 1 else ''} still due today"
                if remaining
                else "Everything completed. The fish approve."
            )

        # Telemetry card
        self.refresh_telemetry_only(rpc_state)

        # Habit Performance & Top Habits
        _clear_layout(self._perf_layout)
        _clear_layout(self._top_layout)
        for idx, habit in enumerate(configs):
            p = round((s["perHabit"][idx] / s["days"]) * 100) if s["days"] else 0
            self._perf_layout.addWidget(self._make_progress_row(habit["name"], p, f"{p}%"))

        order = sorted(range(len(configs)), key=lambda i: s["perHabit"][i], reverse=True)[:5]
        for rank, idx in enumerate(order, start=1):
            p = round((s["perHabit"][idx] / s["days"]) * 100) if s["days"] else 0
            self._top_layout.addWidget(
                self._make_progress_row(f"{rank}. {configs[idx]['name']}", p, f"{s['perHabit'][idx]}×")
            )

        # Month History
        if self.store.selected_history_day is None or self.store.selected_history_day > s["days"]:
            self.store.selected_history_day = (
                today.day
                if (self.store.selected_year == today.year and self.store.selected_month == today.month)
                else 1
            )
        self._hist_month_lbl.setText(f"{month_name} {self.store.selected_year}")
        self._history_chart.set_data(s["daily"], len(configs), self.store.selected_history_day)
        self._render_day_details(self.store.selected_history_day)

    def refresh_telemetry_only(self, rpc_state: dict | None = None) -> None:
        cloud_sync = self.store.state.get("settings", {}).get("rpcSyncEnabled", True)
        worker_sync = (rpc_state or {}).get("habitly_telemetry_enabled", True)
        sync_enabled = bool(cloud_sync and worker_sync)
        tel = self.store.merged_today_telemetry()
        tel_status = str((tel or {}).get("status") or "").lower()
        is_paused = (not sync_enabled) or (tel_status in ("paused", "offline"))
        if is_paused:
            self._tel_pill.setText("● Telemetry Disconnected")
            self._tel_pill.setProperty("state", "paused")
            if self._tel_sub_lbl is not None:
                self._tel_sub_lbl.setText(
                    "Telemetry disconnected — live desktop & gaming sync is turned off in SmartRPC."
                )
        elif tel:
            self._tel_pill.setText("● Live • Connected")
            self._tel_pill.setProperty("state", "live")
            if self._tel_sub_lbl is not None:
                self._tel_sub_lbl.setText(
                    "Whole-day desktop & gaming activity persisted locally & synced every 30 seconds."
                )
        else:
            self._tel_pill.setText("Waiting for Activity")
            self._tel_pill.setProperty("state", "")
            if self._tel_sub_lbl is not None:
                self._tel_sub_lbl.setText(
                    "Whole-day desktop & gaming activity persisted locally & synced every 30 seconds."
                )
        self._tel_pill.style().unpolish(self._tel_pill)
        self._tel_pill.style().polish(self._tel_pill)

        gaming = float((tel or {}).get("gamingMinutes") or 0.0)
        focus = float((tel or {}).get("focusMinutes") or 0.0)
        other = float((tel or {}).get("otherMinutes") or 0.0)
        self._tel_gaming_lbl.setText(_format_mins(gaming))
        self._tel_focus_lbl.setText(_format_mins(focus))
        self._tel_other_lbl.setText(_format_mins(other))

        _clear_layout(self._tel_apps_layout)
        apps = sorted(
            ((k, float(v)) for k, v in ((tel or {}).get("apps") or {}).items() if float(v) > 0),
            key=lambda kv: kv[1],
            reverse=True,
        )[:5]
        if not apps:
            empty = QLabel("No app sessions recorded yet today.")
            empty.setObjectName("CardSub")
            self._tel_apps_layout.addWidget(empty)
        else:
            max_app = max((v for _, v in apps), default=1.0)
            for name, mins in apps:
                pct = min(100, round((mins / max_app) * 100))
                self._tel_apps_layout.addWidget(self._make_progress_row(name, pct, _format_mins(mins)))

        if is_paused:
            self._tel_live_fg.setText(
                '● Telemetry disconnected — re-enable "Sync Telemetry to Habitly" in SmartRPC or Settings to resume tracking.'
            )
            self._tel_live_fg.setStyleSheet("color: #b91c1c; font-size: 11px; font-weight: 700;")
        elif rpc_state:
            fg_exe = rpc_state.get("foreground_exe") or "Idle"
            hab = rpc_state.get("habitly_status") or {}
            cur_app = hab.get("current_app") or fg_exe
            cur_cat = hab.get("current_category") or "other"
            transport = rpc_state.get("transport_detail") or "—"
            self._tel_live_fg.setText(f"Active: {cur_app} [{cur_cat}]  •  Discord: {transport}")
            self._tel_live_fg.setStyleSheet("color: #78817b; font-size: 11px; font-weight: 400;")

    def _make_progress_row(self, label: str, pct: int, right_text: str) -> QWidget:
        w = QWidget()
        gl = QGridLayout(w)
        gl.setContentsMargins(0, 0, 0, 0)
        gl.setHorizontalSpacing(10)
        gl.setVerticalSpacing(3)
        name_lbl = QLabel(label)
        name_lbl.setStyleSheet("font-size: 12px; color: #1d2822;")
        val_lbl = QLabel(right_text)
        val_lbl.setStyleSheet("font-size: 12px; font-weight: 700; color: #255d46;")
        val_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        bar = QProgressBar()
        bar.setObjectName("HabitTrack")
        bar.setRange(0, 100)
        bar.setValue(max(0, min(100, int(pct))))
        bar.setTextVisible(False)
        gl.addWidget(name_lbl, 0, 0)
        gl.addWidget(val_lbl, 0, 1, 2, 1)
        gl.addWidget(bar, 1, 0)
        return w

    def _render_day_details(self, day: int) -> None:
        configs = self.store.state["habitConfigs"]
        completed = []
        missed = []
        for idx, h in enumerate(configs):
            if self.store.get_value(self.store.selected_year, self.store.selected_month, idx, day):
                completed.append(h["name"])
            else:
                missed.append(h["name"])

        d_obj = date(self.store.selected_year, self.store.selected_month, day)
        self._dd_date_lbl.setText(d_obj.strftime("%A, %d %B %Y"))
        total = len(configs)
        pct = round(len(completed) / total * 100) if total else 0
        self._dd_score_lbl.setText(f"{len(completed)}/{total} completed · {pct}%")

        self._dd_completed_lbl.setText(
            "\n".join(f"●  {name}" for name in completed) if completed else "Nothing here."
        )
        self._dd_completed_lbl.setStyleSheet("color: #255d46; font-size: 12px;" if completed else "color: #78817b; font-size: 12px;")
        self._dd_missed_lbl.setText(
            "\n".join(f"○  {name}" for name in missed) if missed else "Nothing here."
        )
        self._dd_missed_lbl.setStyleSheet("color: #78817b; font-size: 12px;")

        d_key = self.store.date_key(self.store.selected_year, self.store.selected_month, day)
        tel = (
            self.store.merged_today_telemetry()
            if d_key == self.store.today_date_key()
            else self.store.telemetry_by_date.get(d_key)
        )
        if tel:
            top_apps = ", ".join(
                f"{n} ({_format_mins(m)})"
                for n, m in sorted((tel.get("apps") or {}).items(), key=lambda kv: float(kv[1]), reverse=True)[:3]
            )
            extra = f"  •  Top apps: {top_apps}" if top_apps else ""
            self._dd_tel_strip.setText(
                f"Smart-RPC Telemetry:  🎮 Gaming {_format_mins(tel.get('gamingMinutes', 0))}  •  "
                f"💻 Focus {_format_mins(tel.get('focusMinutes', 0))}{extra}"
            )
            self._dd_tel_strip.setVisible(True)
        else:
            self._dd_tel_strip.setVisible(False)
