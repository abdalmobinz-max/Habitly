"""Native Habitly Pro Screen-Time & Usage History View with Clickable Pie Chart."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtWidgets import (
    QDateEdit,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from habitly_desktop.store import HabitlyStore
from habitly_desktop.theme import ScreenTimePieWidget, StackedTelemetryBarWidget

CATEGORY_META = {
    "focus": {"label": "Focus / Deep Work", "color": "#255d46"},
    "gaming": {"label": "Gaming", "color": "#e07a5f"},
    "other": {"label": "Other / Media", "color": "#5d8fcb"},
}

APP_COLORS = [
    "#255d46",
    "#e07a5f",
    "#5d8fcb",
    "#d47da6",
    "#3f826b",
    "#e9b44c",
    "#7c69ef",
    "#6c8578",
]

KNOWN_GAMING_APPS = {
    "minecraft", "sklauncher", "cyberpunk 2077", "black myth: wukong",
    "red dead redemption 2", "sekiro", "genshin impact", "valorant",
    "counter-strike 2", "elden ring", "gta v", "fortnite", "rocket league",
    "the witcher 3", "baldur's gate 3", "hollow knight", "stardew valley",
    "terraria", "roblox", "osu!", "java game", "minecraft launcher",
}

KNOWN_FOCUS_APPS = {
    "antigravity", "vs code", "cursor", "intellij idea", "pycharm", "webstorm",
    "clion", "visual studio", "blender", "adobe premiere pro", "davinci resolve",
    "adobe photoshop", "adobe lightroom", "after effects", "adobe illustrator",
    "adobe acrobat", "fusion 360", "python", "node.js", "terminal", "powershell",
    "obsidian", "notion", "figma", "microsoft word", "microsoft excel",
    "microsoft powerpoint", "microsoft onenote", "microsoft office", "claude",
    "claude code", "anki",
}


def _clear_layout(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w is not None:
            w.deleteLater()
        elif item.layout() is not None:
            _clear_layout(item.layout())


def _fmt_mins(mins: float) -> str:
    val = max(0.0, float(mins or 0.0))
    if val >= 60.0:
        return f"{int(val // 60)}h {int(round(val % 60))}m"
    return f"{val:.1f}m" if val < 10 else f"{round(val)}m"


def infer_app_category(app_name: str, app_categories: dict[str, str] | None = None) -> str:
    if app_categories and app_name in app_categories:
        cat = app_categories[app_name]
        if cat in CATEGORY_META:
            return cat
    low = (app_name or "").strip().lower()
    if low in KNOWN_GAMING_APPS:
        return "gaming"
    if low in KNOWN_FOCUS_APPS:
        return "focus"
    return "other"


class HistoryView(QScrollArea):
    """Interactive day-by-day screen time history with clickable pie chart & app logs."""

    date_requested = Signal(str)

    def __init__(self, store: HabitlyStore, parent: QWidget | None = None):
        super().__init__(parent)
        self.store = store
        self._selected_date = date.today().strftime("%Y-%m-%d")
        self._pie_mode = "category"  # "category" | "app"
        self._selected_slice_key: str | None = None
        self._syncing_date = False

        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFrameShape(QFrame.NoFrame)

        content = QWidget()
        content.setObjectName("ScrollContent")
        self.setWidget(content)

        root = QVBoxLayout(content)
        root.setContentsMargins(0, 0, 8, 24)
        root.setSpacing(18)

        # Header + Date Navigation
        top = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        t_lbl = QLabel("Usage & Screen Time History")
        t_lbl.setObjectName("PageTitle")
        s_lbl = QLabel("Inspect past days, click any slice of the pie chart to drill into apps and session logs.")
        s_lbl.setObjectName("CardSub")
        s_lbl.setWordWrap(True)
        title_col.addWidget(t_lbl)
        title_col.addWidget(s_lbl)
        top.addLayout(title_col, stretch=1)

        prev_btn = QPushButton("◀ Prev")
        prev_btn.setObjectName("SecondaryBtn")
        prev_btn.clicked.connect(lambda: self._shift_day(-1))

        self._date_edit = QDateEdit()
        self._date_edit.setCalendarPopup(True)
        self._date_edit.setDisplayFormat("yyyy-MM-dd")
        self._date_edit.setDate(QDate.currentDate())
        self._date_edit.dateChanged.connect(self._on_date_picked)

        next_btn = QPushButton("Next ▶")
        next_btn.setObjectName("SecondaryBtn")
        next_btn.clicked.connect(lambda: self._shift_day(1))

        today_btn = QPushButton("Today")
        today_btn.setObjectName("PrimaryBtn")
        today_btn.clicked.connect(self._jump_today)

        top.addWidget(prev_btn)
        top.addWidget(self._date_edit)
        top.addWidget(next_btn)
        top.addWidget(today_btn)
        root.addLayout(top)

        # Quick Recent Days Pills
        self._quick_days_layout = QHBoxLayout()
        self._quick_days_layout.setSpacing(8)
        root.addLayout(self._quick_days_layout)

        # 5 KPI Cards for Selected Day
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        self._kpi_total, c1 = self._make_kpi("TOTAL SCREEN TIME", "⏱", "#dce9fa")
        self._kpi_focus, c2 = self._make_kpi("FOCUS / DEEP WORK", "💻", "#dff2b4")
        self._kpi_gaming, c3 = self._make_kpi("GAMING", "🎮", "#f5dce8")
        self._kpi_other, c4 = self._make_kpi("OTHER / MEDIA", "🌐", "#faedc5")
        self._kpi_habits, c5 = self._make_kpi("HABITS DONE", "✓", "#eef2ee")
        for c in (c1, c2, c3, c4, c5):
            kpi_row.addWidget(c, stretch=1)
        root.addLayout(kpi_row)

        # Interactive Pie Chart + Clickable Section Inspector
        mid_row = QHBoxLayout()
        mid_row.setSpacing(16)

        pie_card = QFrame()
        pie_card.setObjectName("Card")
        pl = QVBoxLayout(pie_card)
        pl.setContentsMargins(20, 18, 20, 18)
        pl.setSpacing(12)

        pie_head = QHBoxLayout()
        pt_col = QVBoxLayout()
        pt = QLabel("Screen Time Distribution")
        pt.setObjectName("CardTitle")
        ps = QLabel("Click any section of the pie chart to inspect apps and logs.")
        ps.setObjectName("CardSub")
        ps.setWordWrap(True)
        pt_col.addWidget(pt)
        pt_col.addWidget(ps)
        pie_head.addLayout(pt_col, stretch=1)

        self._mode_cat_btn = QPushButton("Categories")
        self._mode_app_btn = QPushButton("Top Apps")
        self._mode_cat_btn.clicked.connect(lambda: self._set_pie_mode("category"))
        self._mode_app_btn.clicked.connect(lambda: self._set_pie_mode("app"))
        pie_head.addWidget(self._mode_cat_btn)
        pie_head.addWidget(self._mode_app_btn)
        pl.addLayout(pie_head)

        self._pie_widget = ScreenTimePieWidget()
        self._pie_widget.slice_clicked.connect(self._on_slice_clicked)
        pl.addWidget(self._pie_widget, alignment=Qt.AlignCenter)

        self._legend_layout = QVBoxLayout()
        self._legend_layout.setSpacing(6)
        pl.addLayout(self._legend_layout)
        pl.addStretch()
        mid_row.addWidget(pie_card, stretch=5)

        # Right-hand Clickable Slice Inspector
        inspector_card = QFrame()
        inspector_card.setObjectName("Card")
        il = QVBoxLayout(inspector_card)
        il.setContentsMargins(20, 18, 20, 18)
        il.setSpacing(12)

        insp_head = QHBoxLayout()
        it_col = QVBoxLayout()
        self._insp_title = QLabel("Section Breakdown")
        self._insp_title.setObjectName("CardTitle")
        self._insp_sub = QLabel("Select a pie slice on the left to view apps and session logs.")
        self._insp_sub.setObjectName("CardSub")
        self._insp_sub.setWordWrap(True)
        it_col.addWidget(self._insp_title)
        it_col.addWidget(self._insp_sub)
        self._insp_badge = QLabel("0m")
        self._insp_badge.setObjectName("MonthBadge")
        insp_head.addLayout(it_col, stretch=1)
        insp_head.addWidget(self._insp_badge)
        il.addLayout(insp_head)

        apps_hdr = QLabel("APPS IN THIS SECTION")
        apps_hdr.setObjectName("StatLabel")
        il.addWidget(apps_hdr)
        self._insp_apps_layout = QVBoxLayout()
        self._insp_apps_layout.setSpacing(8)
        il.addLayout(self._insp_apps_layout)

        logs_hdr = QLabel("ACTIVITY & SESSION LOGS")
        logs_hdr.setObjectName("StatLabel")
        il.addWidget(logs_hdr)
        self._insp_logs_layout = QVBoxLayout()
        self._insp_logs_layout.setSpacing(6)
        il.addLayout(self._insp_logs_layout)
        il.addStretch()

        mid_row.addWidget(inspector_card, stretch=6)
        root.addLayout(mid_row)

        # 14-Day Multi-Day Screen Time Trend Card
        trend_card = QFrame()
        trend_card.setObjectName("Card")
        trl = QVBoxLayout(trend_card)
        trl.setContentsMargins(20, 18, 20, 18)
        trl.setSpacing(10)
        th = QLabel("Last 14 Days Screen Time Breakdown")
        th.setObjectName("CardTitle")
        ts = QLabel("Green = Focus, Coral = Gaming, Blue = Other. Click any day bar to inspect it.")
        ts.setObjectName("CardSub")
        trl.addWidget(th)
        trl.addWidget(ts)
        self._trend_chart = StackedTelemetryBarWidget()
        self._trend_chart.date_clicked.connect(self._select_date_str)
        trl.addWidget(self._trend_chart)
        root.addWidget(trend_card)

    def _make_kpi(self, title: str, icon: str, bg: str) -> tuple[QLabel, QFrame]:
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
        val = QLabel("0m")
        val.setObjectName("StatBig")
        l.addLayout(top)
        l.addWidget(val)
        return val, card

    def selected_date(self) -> str:
        return self._selected_date

    def _set_pie_mode(self, mode: str) -> None:
        self._pie_mode = mode
        self._selected_slice_key = None
        self.refresh()

    def _shift_day(self, delta: int) -> None:
        d = date.fromisoformat(self._selected_date) + timedelta(days=delta)
        self._select_date_str(d.strftime("%Y-%m-%d"))

    def _jump_today(self) -> None:
        self._select_date_str(date.today().strftime("%Y-%m-%d"))

    def _on_date_picked(self, qd: QDate) -> None:
        if self._syncing_date:
            return
        self._select_date_str(qd.toString("yyyy-MM-dd"))

    def _select_date_str(self, date_str: str) -> None:
        self._selected_date = date_str
        self._selected_slice_key = None
        self.date_requested.emit(date_str)
        self.refresh()

    def _on_slice_clicked(self, key: str) -> None:
        self._selected_slice_key = key
        self._render_inspector(self._get_day_telemetry(self._selected_date))

    def _get_day_telemetry(self, date_str: str) -> dict[str, Any]:
        if date_str == self.store.today_date_key():
            return self.store.merged_today_telemetry() or {
                "gamingMinutes": 0.0,
                "focusMinutes": 0.0,
                "otherMinutes": 0.0,
                "apps": {},
                "appCategories": {},
                "logs": [],
            }
        return self.store.telemetry_by_date.get(date_str) or {
            "gamingMinutes": 0.0,
            "focusMinutes": 0.0,
            "otherMinutes": 0.0,
            "apps": {},
            "appCategories": {},
            "logs": [],
        }

    def refresh(self) -> None:
        self._syncing_date = True
        try:
            parts = [int(x) for x in self._selected_date.split("-")]
            self._date_edit.setDate(QDate(parts[0], parts[1], parts[2]))
        except Exception:
            pass
        finally:
            self._syncing_date = False

        self._mode_cat_btn.setObjectName("PrimaryBtn" if self._pie_mode == "category" else "SecondaryBtn")
        self._mode_app_btn.setObjectName("PrimaryBtn" if self._pie_mode == "app" else "SecondaryBtn")
        for b in (self._mode_cat_btn, self._mode_app_btn):
            b.style().unpolish(b)
            b.style().polish(b)

        # Quick Recent Days Pills (last 7 days + any stored telemetry days)
        _clear_layout(self._quick_days_layout)
        today_d = date.today()
        quick_dates = sorted(
            {
                today_d.strftime("%Y-%m-%d"),
                (today_d - timedelta(days=1)).strftime("%Y-%m-%d"),
                *list(self.store.telemetry_by_date.keys())[-6:],
            },
            reverse=True,
        )[:7]
        for d_str in quick_dates:
            lbl = "Today" if d_str == today_d.strftime("%Y-%m-%d") else (
                "Yesterday" if d_str == (today_d - timedelta(days=1)).strftime("%Y-%m-%d") else d_str[5:]
            )
            btn = QPushButton(lbl)
            btn.setObjectName("PrimaryBtn" if d_str == self._selected_date else "SecondaryBtn")
            btn.clicked.connect(lambda _=False, ds=d_str: self._select_date_str(ds))
            self._quick_days_layout.addWidget(btn)
        self._quick_days_layout.addStretch()

        tel = self._get_day_telemetry(self._selected_date)
        gaming = float(tel.get("gamingMinutes") or 0.0)
        focus = float(tel.get("focusMinutes") or 0.0)
        other = float(tel.get("otherMinutes") or 0.0)
        total = gaming + focus + other

        self._kpi_total.setText(_fmt_mins(total))
        self._kpi_focus.setText(_fmt_mins(focus))
        self._kpi_gaming.setText(_fmt_mins(gaming))
        self._kpi_other.setText(_fmt_mins(other))

        # Habits completed on selected_date
        try:
            d_obj = date.fromisoformat(self._selected_date)
            n_hab = len(self.store.state["habitConfigs"])
            done_hab = sum(1 for i in range(n_hab) if self.store.get_value(d_obj.year, d_obj.month, i, d_obj.day))
            self._kpi_habits.setText(f"{done_hab}/{n_hab}")
        except Exception:
            self._kpi_habits.setText("0/0")

        # Build pie slices
        if self._pie_mode == "category":
            slices = [
                {"key": "focus", "label": "Focus / Deep Work", "minutes": focus, "color": CATEGORY_META["focus"]["color"]},
                {"key": "gaming", "label": "Gaming", "minutes": gaming, "color": CATEGORY_META["gaming"]["color"]},
                {"key": "other", "label": "Other / Media", "minutes": other, "color": CATEGORY_META["other"]["color"]},
            ]
        else:
            apps_sorted = sorted(
                ((k, float(v)) for k, v in (tel.get("apps") or {}).items() if float(v) > 0),
                key=lambda kv: kv[1],
                reverse=True,
            )
            top_apps = apps_sorted[:6]
            rest_mins = sum(v for _, v in apps_sorted[6:])
            slices = [
                {
                    "key": f"app:{name}",
                    "label": name,
                    "minutes": mins,
                    "color": APP_COLORS[idx % len(APP_COLORS)],
                }
                for idx, (name, mins) in enumerate(top_apps)
            ]
            if rest_mins > 0:
                slices.append({"key": "app:__other__", "label": "Other Apps", "minutes": rest_mins, "color": "#a8bbb0"})

        self._pie_widget.set_slices(slices, selected_key=self._selected_slice_key)
        self._selected_slice_key = self._pie_widget.selected_key()

        # Render clickable legend rows
        _clear_layout(self._legend_layout)
        active_slices = [s for s in slices if s["minutes"] > 0]
        if not active_slices:
            empty = QLabel("No recorded usage for this date.")
            empty.setObjectName("CardSub")
            self._legend_layout.addWidget(empty)
        else:
            for s in active_slices:
                pct = round((s["minutes"] / total) * 100) if total > 0 else 0
                is_sel = s["key"] == self._selected_slice_key
                row_btn = QPushButton(f"●  {s['label']}   —   {_fmt_mins(s['minutes'])} ({pct}%)")
                row_btn.setCursor(Qt.PointingHandCursor)
                row_btn.setStyleSheet(
                    f"text-align: left; padding: 8px 12px; border-radius: 10px; font-weight: 700;"
                    f"color: {'#ffffff' if is_sel else '#1d2822'};"
                    f"background-color: {s['color'] if is_sel else '#fcfdfc'};"
                    f"border: 1px solid {s['color'] if is_sel else '#e4e9e4'};"
                )
                row_btn.clicked.connect(lambda _=False, k=s["key"]: self._select_slice_from_legend(k))
                self._legend_layout.addWidget(row_btn)

        self._render_inspector(tel)

        # Render 14-day trend
        trend_items = []
        for offset in range(13, -1, -1):
            d_obj = today_d - timedelta(days=offset)
            ds = d_obj.strftime("%Y-%m-%d")
            dt = self._get_day_telemetry(ds)
            trend_items.append(
                {
                    "date": ds,
                    "label": d_obj.strftime("%d"),
                    "gaming": float(dt.get("gamingMinutes") or 0.0),
                    "focus": float(dt.get("focusMinutes") or 0.0),
                    "other": float(dt.get("otherMinutes") or 0.0),
                }
            )
        self._trend_chart.set_days(trend_items, selected_date=self._selected_date)

    def _select_slice_from_legend(self, key: str) -> None:
        self._selected_slice_key = key
        self.refresh()

    def _render_inspector(self, tel: dict[str, Any]) -> None:
        _clear_layout(self._insp_apps_layout)
        _clear_layout(self._insp_logs_layout)

        apps_map: dict[str, float] = {
            str(k): float(v) for k, v in (tel.get("apps") or {}).items() if float(v) > 0
        }
        app_cats: dict[str, str] = tel.get("appCategories") or {}
        logs: list[dict[str, Any]] = tel.get("logs") or []

        key = self._selected_slice_key
        if not key:
            self._insp_title.setText("Section Breakdown")
            self._insp_sub.setText(f"No tracked activity on {self._selected_date} yet.")
            self._insp_badge.setText("0m")
            return

        if key in CATEGORY_META:
            cat_label = CATEGORY_META[key]["label"]
            filtered_apps = sorted(
                ((n, m) for n, m in apps_map.items() if infer_app_category(n, app_cats) == key),
                key=lambda kv: kv[1],
                reverse=True,
            )
            filtered_logs = [lg for lg in logs if lg.get("category") == key]
            sec_total = float(
                tel.get({"gaming": "gamingMinutes", "focus": "focusMinutes", "other": "otherMinutes"}[key]) or 0.0
            )
            self._insp_title.setText(f"{cat_label} Breakdown")
            self._insp_sub.setText(f"Apps and session logs under {cat_label} on {self._selected_date}.")
            self._insp_badge.setText(_fmt_mins(sec_total))
        elif key == "app:__other__":
            apps_sorted = sorted(apps_map.items(), key=lambda kv: kv[1], reverse=True)
            filtered_apps = apps_sorted[6:]
            names_set = {n for n, _ in filtered_apps}
            filtered_logs = [lg for lg in logs if lg.get("app") in names_set]
            sec_total = sum(m for _, m in filtered_apps)
            self._insp_title.setText("Other Apps Breakdown")
            self._insp_sub.setText(f"Remaining apps used on {self._selected_date}.")
            self._insp_badge.setText(_fmt_mins(sec_total))
        else:
            app_name = key.replace("app:", "", 1)
            sec_total = float(apps_map.get(app_name, 0.0))
            filtered_apps = [(app_name, sec_total)] if sec_total > 0 else []
            filtered_logs = [lg for lg in logs if lg.get("app") == app_name]
            cat_name = CATEGORY_META[infer_app_category(app_name, app_cats)]["label"]
            self._insp_title.setText(app_name)
            self._insp_sub.setText(f"Category: {cat_name}  •  Recorded on {self._selected_date}")
            self._insp_badge.setText(_fmt_mins(sec_total))

        if not filtered_apps:
            no_apps = QLabel("No per-app breakdown logged in this section.")
            no_apps.setObjectName("CardSub")
            self._insp_apps_layout.addWidget(no_apps)
        else:
            max_m = max((m for _, m in filtered_apps), default=1.0)
            for name, mins in filtered_apps[:10]:
                row = QFrame()
                row.setObjectName("SubCard")
                rl = QVBoxLayout(row)
                rl.setContentsMargins(12, 9, 12, 9)
                rl.setSpacing(5)
                top_r = QHBoxLayout()
                n_lbl = QLabel(name)
                n_lbl.setStyleSheet("font-size: 12px; font-weight: 700; color: #1d2822;")
                v_lbl = QLabel(_fmt_mins(mins))
                v_lbl.setStyleSheet("font-size: 12px; font-weight: 700; color: #255d46;")
                top_r.addWidget(n_lbl, stretch=1)
                top_r.addWidget(v_lbl)
                bar = QProgressBar()
                bar.setObjectName("HabitTrack")
                bar.setRange(0, 100)
                bar.setValue(max(2, min(100, round((mins / max_m) * 100))))
                bar.setTextVisible(False)
                rl.addLayout(top_r)
                rl.addWidget(bar)
                self._insp_apps_layout.addWidget(row)

        if not filtered_logs:
            no_logs = QLabel("Session timestamps are recorded locally as SmartRPC runs.")
            no_logs.setObjectName("CardSub")
            no_logs.setWordWrap(True)
            self._insp_logs_layout.addWidget(no_logs)
        else:
            for lg in reversed(filtered_logs[-12:]):
                secs = float(lg.get("seconds") or 0.0)
                dur_txt = f"{round(secs)}s" if secs < 60 else _fmt_mins(secs / 60.0)
                title_txt = str(lg.get("title") or lg.get("app") or "")
                item = QFrame()
                item.setObjectName("SubCard")
                il = QHBoxLayout(item)
                il.setContentsMargins(10, 7, 10, 7)
                t_lbl = QLabel(f"{lg.get('start', '')}–{lg.get('end', '')}")
                t_lbl.setStyleSheet("font-size: 11px; color: #78817b; font-weight: 600;")
                d_lbl = QLabel(f"{lg.get('app', '')}: {title_txt}")
                d_lbl.setStyleSheet("font-size: 11px; color: #1d2822;")
                d_lbl.setWordWrap(True)
                s_lbl = QLabel(dur_txt)
                s_lbl.setStyleSheet("font-size: 11px; font-weight: 700; color: #255d46;")
                il.addWidget(t_lbl)
                il.addWidget(d_lbl, stretch=1)
                il.addWidget(s_lbl)
                self._insp_logs_layout.addWidget(item)
