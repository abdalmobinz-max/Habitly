"""Centralized state, date helpers, legacy key migration, stats, and auto-habit rules."""

from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
import re
from typing import Any
import uuid

MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]

DEFAULT_HABITS = [
    "Read for 30 minutes",
    "Workout",
    "Drink enough water",
    "Study / deep work",
    "Go outside",
    "Sleep on time",
    "Practice a skill",
    "Journal",
]


def normalize_rule(rule: Any) -> dict[str, Any] | None:
    if not isinstance(rule, dict):
        return None
    r_type = rule.get("type")
    if r_type not in ("focus_min", "gaming_max"):
        return None
    try:
        mins = int(float(rule.get("minutes") or 60))
    except (TypeError, ValueError):
        mins = 60
    mins = max(1, min(1440, mins))
    return {"type": r_type, "minutes": mins}


def create_default_habit_configs(names: list[str] | None = None) -> list[dict[str, Any]]:
    src = names if names else DEFAULT_HABITS
    return [{"id": f"h_{idx}", "name": str(name or "Unnamed habit"), "rule": None} for idx, name in enumerate(src)]


def create_default_state() -> dict[str, Any]:
    configs = create_default_habit_configs()
    return {
        "habits": [h["name"] for h in configs],
        "habitConfigs": configs,
        "data": {},
        "lockedDays": {},
        "settings": {"rpcSyncEnabled": True},
        "lastSaved": None,
    }


def migrate_legacy_habit_keys(data: Any, habit_configs: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    if not isinstance(data, dict):
        return {}
    next_data: dict[str, dict[str, int]] = {}
    for m_key, bucket in data.items():
        if not isinstance(bucket, dict):
            continue
        next_bucket: dict[str, int] = {}
        for entry_key, val in bucket.items():
            if not val:
                continue
            match = re.match(r"^(\d+)-(\d+)$", str(entry_key))
            if match:
                idx = int(match.group(1))
                day = int(match.group(2))
                if 0 <= idx < len(habit_configs):
                    next_bucket[f"{habit_configs[idx]['id']}-{day}"] = 1
                else:
                    next_bucket[str(entry_key)] = 1
            else:
                next_bucket[str(entry_key)] = 1
        next_data[str(m_key)] = next_bucket
    return next_data


def normalize_state(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return create_default_state()

    raw_habits = raw.get("habits")
    if not isinstance(raw_habits, list) or not raw_habits:
        raw_habits = list(DEFAULT_HABITS)

    raw_configs = raw.get("habitConfigs")
    habit_configs: list[dict[str, Any]] = []
    if isinstance(raw_configs, list) and raw_configs:
        for idx, item in enumerate(raw_configs):
            if not isinstance(item, dict):
                continue
            hid = str(item.get("id") or "").strip() or f"h_{idx}"
            fallback_name = raw_habits[idx] if idx < len(raw_habits) else "Unnamed habit"
            name = str(item.get("name") or fallback_name or "Unnamed habit")
            habit_configs.append({"id": hid, "name": name, "rule": normalize_rule(item.get("rule"))})
    if not habit_configs:
        habit_configs = [
            {"id": f"h_{idx}", "name": str(name or "Unnamed habit"), "rule": None}
            for idx, name in enumerate(raw_habits)
        ]

    migrated = migrate_legacy_habit_keys(raw.get("data"), habit_configs)
    settings_raw = raw.get("settings") if isinstance(raw.get("settings"), dict) else {}
    rpc_sync = settings_raw.get("rpcSyncEnabled")
    if not isinstance(rpc_sync, bool):
        rpc_sync = True

    raw_locked = raw.get("lockedDays") if isinstance(raw.get("lockedDays"), dict) else {}
    locked_days: dict[str, dict[str, Any]] = {}
    for d_key, info in raw_locked.items():
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(d_key)) or not isinstance(info, dict):
            continue
        locked_days[str(d_key)] = {
            "date": str(d_key),
            "lockedAt": str(info.get("lockedAt") or ""),
            "done": max(0, int(info.get("done") or 0)),
            "total": max(0, int(info.get("total") or 0)),
            "remaining": max(0, int(info.get("remaining") or 0)),
            "habitsDone": [str(x) for x in (info.get("habitsDone") or [])],
            "autoLocked": bool(info.get("autoLocked")),
        }

    return {
        "habits": [h["name"] for h in habit_configs],
        "habitConfigs": habit_configs,
        "data": migrated,
        "lockedDays": locked_days,
        "settings": {"rpcSyncEnabled": rpc_sync},
        "lastSaved": raw.get("lastSaved"),
    }


def format_rule_badge(rule: dict[str, Any] | None) -> str:
    if not rule:
        return ""
    if rule.get("type") == "focus_min":
        return f"Focus ≥ {rule.get('minutes', 60)}m"
    if rule.get("type") == "gaming_max":
        return f"Gaming ≤ {rule.get('minutes', 60)}m"
    return ""


def evaluate_rule(rule: dict[str, Any] | None, telemetry: dict[str, Any] | None) -> bool | None:
    if not rule or not telemetry:
        return None
    focus_mins = float(telemetry.get("focusMinutes") or 0.0)
    gaming_mins = float(telemetry.get("gamingMinutes") or 0.0)
    r_type = rule.get("type")
    threshold = float(rule.get("minutes") or 60)
    if r_type == "focus_min":
        return focus_mins >= threshold
    if r_type == "gaming_max":
        return gaming_mins <= threshold
    return None


@dataclass
class HabitlyStore:
    state: dict[str, Any] = field(default_factory=create_default_state)
    selected_year: int = field(default_factory=lambda: date.today().year)
    selected_month: int = field(default_factory=lambda: date.today().month)  # 1..12
    selected_history_day: int | None = None
    dirty: bool = False
    today_telemetry: dict[str, Any] | None = None
    live_telemetry: dict[str, Any] | None = None
    telemetry_by_date: dict[str, dict[str, Any]] = field(default_factory=dict)

    @staticmethod
    def days_in_month(y: int, m: int) -> int:
        return calendar.monthrange(y, m)[1]

    @staticmethod
    def month_key(y: int, m: int) -> str:
        return f"{y}-{m:02d}"

    @staticmethod
    def date_key(y: int, m: int, d: int) -> str:
        return f"{y}-{m:02d}-{d:02d}"

    @staticmethod
    def today_date_key() -> str:
        return date.today().strftime("%Y-%m-%d")

    def data_for(self, y: int, m: int) -> dict[str, int]:
        k = self.month_key(y, m)
        if k not in self.state["data"] or not isinstance(self.state["data"][k], dict):
            self.state["data"][k] = {}
        return self.state["data"][k]

    def sync_habits_array(self) -> None:
        self.state["habits"] = [h["name"] for h in self.state["habitConfigs"]]

    def get_value(self, y: int, m: int, habit_index: int, day: int) -> bool:
        bucket = self.state.get("data", {}).get(self.month_key(y, m), {})
        configs = self.state.get("habitConfigs", [])
        if 0 <= habit_index < len(configs):
            hid = configs[habit_index]["id"]
            if bucket.get(f"{hid}-{day}"):
                return True
        return bool(bucket.get(f"{habit_index}-{day}"))

    def set_value(self, y: int, m: int, habit_index: int, day: int, value: bool) -> bool:
        if self.is_day_locked(y, m, day):
            return False
        bucket = self.data_for(y, m)
        configs = self.state.get("habitConfigs", [])
        if 0 <= habit_index < len(configs):
            hid = configs[habit_index]["id"]
            key = f"{hid}-{day}"
            bucket.pop(f"{habit_index}-{day}", None)
        else:
            key = f"{habit_index}-{day}"
        if value:
            bucket[key] = 1
        else:
            bucket.pop(key, None)
        self.dirty = True
        return True

    @staticmethod
    def day_age_days(y: int, m: int, d: int) -> int:
        return (date.today() - date(y, m, d)).days

    def is_day_auto_locked(self, y: int, m: int, d: int) -> bool:
        return self.day_age_days(y, m, d) > 1

    def is_day_manually_locked(self, y: int, m: int, d: int) -> bool:
        d_key = self.date_key(y, m, d)
        return bool((self.state.get("lockedDays") or {}).get(d_key))

    def is_day_locked(self, y: int, m: int, d: int) -> bool:
        return self.is_day_manually_locked(y, m, d) or self.is_day_auto_locked(y, m, d)

    def get_lock_info(self, y: int, m: int, d: int) -> dict[str, Any] | None:
        d_key = self.date_key(y, m, d)
        locked_map = self.state.get("lockedDays") or {}
        if d_key in locked_map and isinstance(locked_map[d_key], dict):
            return locked_map[d_key]
        if self.is_day_auto_locked(y, m, d):
            configs = self.state.get("habitConfigs", [])
            done_ids = [
                h["id"]
                for idx, h in enumerate(configs)
                if self.get_value(y, m, idx, d)
            ]
            done = len(done_ids)
            total = len(configs)
            return {
                "date": d_key,
                "done": done,
                "total": total,
                "remaining": max(0, total - done),
                "habitsDone": done_ids,
                "autoLocked": True,
            }
        return None

    def lock_day(self, y: int, m: int, d: int, auto_locked: bool = False) -> tuple[dict[str, Any], bool]:
        from datetime import timezone
        d_key = self.date_key(y, m, d)
        locked_map = self.state.setdefault("lockedDays", {})
        if d_key in locked_map and isinstance(locked_map[d_key], dict):
            return locked_map[d_key], False
        configs = self.state.get("habitConfigs", [])
        done_ids = [
            h["id"]
            for idx, h in enumerate(configs)
            if self.get_value(y, m, idx, d)
        ]
        done = len(done_ids)
        total = len(configs)
        rec = {
            "date": d_key,
            "lockedAt": datetime.now(timezone.utc).isoformat(),
            "done": done,
            "total": total,
            "remaining": max(0, total - done),
            "habitsDone": done_ids,
            "autoLocked": bool(auto_locked),
        }
        locked_map[d_key] = rec
        self.dirty = True
        return rec, True

    def auto_lock_expired_days(self, lookback_days: int = 60) -> list[dict[str, Any]]:
        created: list[dict[str, Any]] = []
        today = date.today()
        locked_map = self.state.setdefault("lockedDays", {})
        for delta in range(2, lookback_days + 1):
            dt = today - timedelta(days=delta)
            d_key = self.date_key(dt.year, dt.month, dt.day)
            if d_key not in locked_map:
                m_bucket = (self.state.get("data") or {}).get(self.month_key(dt.year, dt.month), {})
                has_any = any(str(k).endswith(f"-{dt.day}") for k in m_bucket.keys())
                if has_any:
                    rec, is_new = self.lock_day(dt.year, dt.month, dt.day, auto_locked=True)
                    if is_new:
                        created.append(rec)
        return created

    def add_habit(self, name: str = "New habit") -> None:
        hid = f"h_{uuid.uuid4().hex[:8]}"
        self.state["habitConfigs"].append({"id": hid, "name": name, "rule": None})
        self.sync_habits_array()
        self.dirty = True

    def remove_habit(self, index: int) -> bool:
        configs = self.state["habitConfigs"]
        if len(configs) <= 1 or not (0 <= index < len(configs)):
            return False
        configs.pop(index)
        self.sync_habits_array()
        self.dirty = True
        return True

    def selected_stats(self) -> dict[str, Any]:
        days = self.days_in_month(self.selected_year, self.selected_month)
        daily = [0] * days
        configs = self.state["habitConfigs"]
        per_habit = [0] * len(configs)
        for h in range(len(configs)):
            for d in range(1, days + 1):
                if self.get_value(self.selected_year, self.selected_month, h, d):
                    daily[d - 1] += 1
                    per_habit[h] += 1
        return {"days": days, "daily": daily, "perHabit": per_habit, "done": sum(per_habit)}

    def current_day_stats(self) -> dict[str, Any]:
        today = date.today()
        total = len(self.state["habitConfigs"])
        done = sum(1 for h in range(total) if self.get_value(today.year, today.month, h, today.day))
        return {"done": done, "total": total, "pct": (done / total * 100.0) if total else 0.0}

    def week_stats(self) -> dict[str, Any]:
        today = date.today()
        # Match JS start.setDate(day - start.getDay() + 1) (Monday-based week)
        monday = today - timedelta(days=today.weekday())
        total = 0
        done = 0
        n_habits = len(self.state["habitConfigs"])
        for i in range(7):
            cur = monday + timedelta(days=i)
            total += n_habits
            for h in range(n_habits):
                if self.get_value(cur.year, cur.month, h, cur.day):
                    done += 1
        return {"done": done, "total": total, "pct": (done / total * 100.0) if total else 0.0}

    def best_streak(self) -> int:
        s = self.selected_stats()
        run = 0
        best = 0
        for v in s["daily"]:
            if v > 0:
                run += 1
                best = max(best, run)
            else:
                run = 0
        return best

    def merged_today_telemetry(self) -> dict[str, Any] | None:
        """Merge persisted cloud telemetry with cumulative local whole-day snapshot without resetting."""
        base = self.today_telemetry or {}
        live = self.live_telemetry or {}
        if not base and not live:
            return None
        gaming = max(float(base.get("gamingMinutes") or 0.0), float(live.get("gamingMinutes") or 0.0))
        focus = max(float(base.get("focusMinutes") or 0.0), float(live.get("focusMinutes") or 0.0))
        other = max(float(base.get("otherMinutes") or 0.0), float(live.get("otherMinutes") or 0.0))

        apps: dict[str, float] = {}
        for src in (base.get("apps") or {}, live.get("apps") or {}):
            for k, v in src.items():
                apps[k] = max(apps.get(k, 0.0), float(v or 0.0))

        app_cats = dict(base.get("appCategories") or {})
        app_cats.update(live.get("appCategories") or {})
        logs = live.get("logs") if live.get("logs") else (base.get("logs") or [])
        return {
            "gamingMinutes": round(gaming, 2),
            "focusMinutes": round(focus, 2),
            "otherMinutes": round(other, 2),
            "apps": apps,
            "appCategories": app_cats,
            "logs": list(logs),
            "source": live.get("source") or base.get("source") or "smart-rpc",
        }

    def habit_descriptive_stats(self, habit_index: int) -> dict[str, Any]:
        """Compute detailed streak, weekday vs weekend split, and daily status list for a habit."""
        days = self.days_in_month(self.selected_year, self.selected_month)
        done_days: list[bool] = []
        weekday_done = weekday_total = 0
        weekend_done = weekend_total = 0
        cur_streak = 0
        best_streak = 0
        for d in range(1, days + 1):
            checked = self.get_value(self.selected_year, self.selected_month, habit_index, d)
            done_days.append(checked)
            d_obj = date(self.selected_year, self.selected_month, d)
            if d_obj.weekday() >= 5:
                weekend_total += 1
                if checked:
                    weekend_done += 1
            else:
                weekday_total += 1
                if checked:
                    weekday_done += 1
            if checked:
                cur_streak += 1
                best_streak = max(best_streak, cur_streak)
            else:
                cur_streak = 0

        # Current active streak ending today (if viewing current month)
        today = date.today()
        active_streak = 0
        if self.selected_year == today.year and self.selected_month == today.month:
            for d in range(today.day, 0, -1):
                if done_days[d - 1]:
                    active_streak += 1
                else:
                    break
        else:
            active_streak = cur_streak

        done_count = sum(1 for x in done_days if x)
        return {
            "days": days,
            "doneCount": done_count,
            "pct": round((done_count / days) * 100) if days else 0,
            "activeStreak": active_streak,
            "bestStreak": best_streak,
            "weekdayPct": round((weekday_done / weekday_total) * 100) if weekday_total else 0,
            "weekendPct": round((weekend_done / weekend_total) * 100) if weekend_total else 0,
            "doneDays": done_days,
        }

    def apply_today_telemetry_rules(self) -> int:
        if not self.state.get("settings", {}).get("rpcSyncEnabled", True):
            return 0
        today = date.today()
        if self.is_day_locked(today.year, today.month, today.day):
            return 0
        tel = self.merged_today_telemetry()
        if not tel:
            return 0
        changed = 0
        for idx, habit in enumerate(self.state["habitConfigs"]):
            rule = habit.get("rule")
            if not rule:
                continue
            expected = evaluate_rule(rule, tel)
            if expected is None:
                continue
            current = self.get_value(today.year, today.month, idx, today.day)
            if current != expected:
                self.set_value(today.year, today.month, idx, today.day, expected)
                changed += 1
        return changed
