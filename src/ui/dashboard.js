import {
  MONTHS,
  bestStreak,
  currentDayStats,
  dateKey,
  escapeHTML,
  getLockInfo,
  getValue,
  isDayLocked,
  selectedStats,
  store,
  weekStats
} from "../state/store.js";
import { watchHistoryDayTelemetry } from "../services/storage.js";
import { formatRuleBadge } from "../services/telemetryRules.js";

function donut(id, pct, textId, noteId, note) {
  const el = document.getElementById(id);
  const txt = document.getElementById(textId);
  const noteEl = document.getElementById(noteId);
  if (el) el.style.setProperty("--p", pct);
  if (txt) txt.textContent = Math.round(pct) + "%";
  if (noteEl) noteEl.textContent = note;
}

function formatMins(mins) {
  const val = Number(mins || 0);
  return val >= 100 ? `${Math.round(val)}m` : `${val.toFixed(1)}m`;
}

export function renderTelemetryCard() {
  const pill = document.getElementById("telemetrySyncPill");
  const gamingEl = document.getElementById("telemetryGamingMins");
  const focusEl = document.getElementById("telemetryFocusMins");
  const otherEl = document.getElementById("telemetryOtherMins");
  const appsEl = document.getElementById("telemetryAppsList");
  const subEl = document.getElementById("telemetrySubtitle");
  if (!pill || !gamingEl || !focusEl || !otherEl || !appsEl) return;

  const syncEnabled = store.state.settings?.rpcSyncEnabled !== false;
  const tel = store.todayTelemetry;
  const telStatus = String(tel?.status || "").toLowerCase();

  if (!syncEnabled || telStatus === "paused" || telStatus === "offline") {
    pill.textContent = "● Telemetry Disconnected";
    pill.className = "telemetry-pill paused";
    if (subEl) subEl.textContent = "Telemetry disconnected — sync is turned off in SmartRPC or Habitly Settings.";
  } else if (tel) {
    pill.textContent = "● Live • Connected";
    pill.className = "telemetry-pill live";
    if (subEl) subEl.textContent = "Connected to Smart-RPC — active desktop & gaming durations sync every 30s.";
  } else {
    pill.textContent = "Waiting for Smart-RPC";
    pill.className = "telemetry-pill";
    if (subEl) subEl.textContent = "Run Smart-RPC on desktop with Sync Telemetry enabled to see today's activity.";
  }

  const gaming = Number(tel?.gamingMinutes || 0);
  const focus = Number(tel?.focusMinutes || 0);
  const other = Number(tel?.otherMinutes || 0);

  gamingEl.textContent = formatMins(gaming);
  focusEl.textContent = formatMins(focus);
  otherEl.textContent = formatMins(other);

  const entries = Object.entries(tel?.apps || {})
    .map(([name, mins]) => [name, Number(mins || 0)])
    .filter(([, mins]) => mins > 0)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 5);

  if (!entries.length) {
    appsEl.innerHTML = `<div class="empty-day">No app sessions recorded yet today.</div>`;
    return;
  }

  const maxApp = Math.max(...entries.map(([, m]) => m), 1);
  appsEl.innerHTML = entries
    .map(([name, mins]) => {
      const pct = Math.min(100, Math.round((mins / maxApp) * 100));
      return `
        <div class="telemetry-app-row">
          <div>
            <div>${escapeHTML(name)}</div>
            <div class="track" style="margin-top:4px"><div class="fill" style="width:${pct}%"></div></div>
          </div>
          <b>${formatMins(mins)}</b>
        </div>
      `;
    })
    .join("");
}

export function renderDueToday(day) {
  const d = store.now.getDate();
  const m = store.now.getMonth();
  const y = store.now.getFullYear();
  const box = document.getElementById("dueList");
  const lockBtn = document.getElementById("lockDayBtn");
  const lockBanner = document.getElementById("dayLockedBanner");
  if (!box) return;

  const locked = isDayLocked(y, m, d);
  const lockInfo = getLockInfo(y, m, d);
  const remaining = lockInfo ? Number(lockInfo.remaining ?? Math.max(0, day.total - day.done)) : Math.max(0, day.total - day.done);
  const fishWord = remaining === 1 ? "fish" : "fishes";

  if (lockBtn) {
    lockBtn.disabled = locked;
    lockBtn.className = locked ? "lock-day-btn locked" : "lock-day-btn";
    lockBtn.textContent = locked ? "🔒 Day locked" : "🔒 Lock the day";
  }

  if (lockBanner) {
    if (locked) {
      lockBanner.style.display = "flex";
      lockBanner.innerHTML = `<span>🔒</span><span>You are done for the day with <strong>${remaining} ${fishWord}</strong> left in aquarium. Progress refreshes automatically tomorrow.</span>`;
    } else {
      lockBanner.style.display = "none";
      lockBanner.textContent = "";
    }
  }

  box.innerHTML = store.state.habitConfigs
    .map((habit, i) => {
      const done = getValue(y, m, i, d);
      const badge = formatRuleBadge(habit.rule);
      return `<label class="due-item ${done ? "done" : ""} ${locked ? "locked-item" : ""}">
        <div class="due-left">
          <input class="due-check" type="checkbox" data-today="${i}" ${done ? "checked" : ""} ${locked ? "disabled" : ""}>
          <span>${escapeHTML(habit.name)}</span>
          ${badge ? `<span class="rule-pill" title="Auto-synced with Smart-RPC">${escapeHTML(badge)}</span>` : ""}
        </div>
        <small>${locked ? (done ? "Locked ✓" : "Locked") : (done ? "Done ✓" : "Due today")}</small>
      </label>`;
    })
    .join("");

  const aqText = document.getElementById("aquariumText");
  if (aqText) {
    if (locked) {
      aqText.textContent = `You are done for the day with ${remaining} ${fishWord} left in aquarium.`;
    } else {
      aqText.textContent = remaining
        ? `${remaining} habit${remaining > 1 ? "s" : ""} still due today`
        : "Everything completed. The fish approve.";
    }
  }
}

export function renderDashboard() {
  const s = selectedStats();
  const day = currentDayStats();
  const week = weekStats();
  const totalSlots = s.days * store.state.habitConfigs.length;
  const monthPct = totalSlots ? (s.done / totalSlots) * 100 : 0;

  document.getElementById("dateLine").textContent = store.now.toLocaleDateString("en-IN", {
    weekday: "long",
    day: "numeric",
    month: "long"
  });
  document.getElementById("greeting").textContent =
    store.now.getHours() < 12 ? "Good morning." : store.now.getHours() < 18 ? "Good afternoon." : "Good evening.";
  document.getElementById("monthBadge").textContent = `${MONTHS[store.selectedMonth]} ${store.selectedYear}`;
  document.getElementById("doneCount").textContent = s.done;
  document.getElementById("dueTodayCount").textContent = Math.max(0, day.total - day.done);
  document.getElementById("bestStreak").textContent = bestStreak();
  document.getElementById("weekRate").textContent = Math.round(week.pct) + "%";

  donut("dailyDonut", day.pct, "dailyPct", "dailyNote", `${day.done} of ${day.total} completed`);
  donut("weeklyDonut", week.pct, "weeklyPct", "weeklyNote", `${week.done} of ${week.total} completed`);
  donut("monthlyDonut", monthPct, "monthlyPct", "monthlyNote", `${s.done} of ${totalSlots} completed`);

  const max = Math.max(...s.daily, 1);
  document.getElementById("chart").innerHTML = s.daily
    .map(
      (v, i) =>
        `<div class="chart-col" title="Day ${i + 1}: ${v} completed"><div class="chart-bar" style="height:${Math.max(4, (v / max) * 100)}%"></div><span class="day-label">${(i + 1) % 5 === 0 ? i + 1 : ""}</span></div>`
    )
    .join("");

  renderDueToday(day);
  renderTelemetryCard();

  const perf = document.getElementById("performance");
  perf.innerHTML = store.state.habitConfigs
    .map((h, i) => {
      const p = s.days ? Math.round((s.perHabit[i] / s.days) * 100) : 0;
      return `<div class="habit-line"><div><small>${escapeHTML(h.name)}</small><div class="track"><div class="fill" style="width:${p}%"></div></div></div><b>${p}%</b></div>`;
    })
    .join("");

  const order = [...store.state.habitConfigs.keys()].sort((a, b) => s.perHabit[b] - s.perHabit[a]).slice(0, 5);
  document.getElementById("topHabits").innerHTML = order
    .map(
      (i, n) =>
        `<div class="habit-line"><div><small>${n + 1}. ${escapeHTML(store.state.habitConfigs[i].name)}</small><div class="track"><div class="fill" style="width:${s.days ? (s.perHabit[i] / s.days) * 100 : 0}%"></div></div></div><b>${s.perHabit[i]}×</b></div>`
    )
    .join("");
}

export function renderDayDetails(day) {
  const completed = [];
  const missed = [];
  store.state.habitConfigs.forEach((habit, index) => {
    (getValue(store.selectedYear, store.selectedMonth, index, day) ? completed : missed).push(habit.name);
  });

  const total = store.state.habitConfigs.length;
  const pct = total ? Math.round((completed.length / total) * 100) : 0;
  const dateLabel = new Date(store.selectedYear, store.selectedMonth, day).toLocaleDateString("en-IN", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric"
  });
  const list = (items, type) =>
    items.length
      ? items.map(h => `<div class="detail-habit"><span class="detail-dot ${type}"></span>${escapeHTML(h)}</div>`).join("")
      : `<div class="empty-day">Nothing here.</div>`;

  const dKey = dateKey(store.selectedYear, store.selectedMonth, day);
  const tel = store.telemetryByDate[dKey];
  let telemetryStrip = "";
  if (tel) {
    const topApps = Object.entries(tel.apps || {})
      .sort((a, b) => Number(b[1]) - Number(a[1]))
      .slice(0, 3)
      .map(([n, m]) => `${escapeHTML(n)} (${formatMins(m)})`)
      .join(", ");
    telemetryStrip = `
      <div class="day-telemetry-strip">
        <b>Smart-RPC Telemetry:</b>
        <span>🎮 Gaming: ${formatMins(tel.gamingMinutes)}</span>
        <span>💻 Focus: ${formatMins(tel.focusMinutes)}</span>
        ${topApps ? `<span>Top apps: ${topApps}</span>` : ""}
      </div>
    `;
  }

  document.getElementById("dayDetails").innerHTML = `
    <div class="day-details-head">
      <div><b>${dateLabel}</b><div class="sub">A complete record of that day's routine.</div></div>
      <span class="day-score">${completed.length}/${total} completed · ${pct}%</span>
    </div>
    <div class="day-detail-grid">
      <div class="day-detail-col"><div class="day-detail-title">✓ What you completed</div>${list(completed, "done")}</div>
      <div class="day-detail-col"><div class="day-detail-title">○ What you missed</div>${list(missed, "missed")}</div>
    </div>
    ${telemetryStrip}
  `;
}

export function renderMonthHistory() {
  const s = selectedStats();
  const days = s.days;
  if (store.selectedHistoryDay === null || store.selectedHistoryDay > days) {
    store.selectedHistoryDay =
      store.selectedYear === store.now.getFullYear() && store.selectedMonth === store.now.getMonth()
        ? store.now.getDate()
        : 1;
  }

  document.getElementById("historyMonthLabel").textContent = `${MONTHS[store.selectedMonth]} ${store.selectedYear}`;
  // Scale every day against the TOTAL number of habits, not the busiest day.
  // Otherwise, a day with 1 completed habit can incorrectly appear as a full-height bar.
  const totalHabits = Math.max(store.state.habitConfigs.length, 1);
  const chartHeight = 235;
  const chart = document.getElementById("historyChart");
  chart.innerHTML = s.daily
    .map((count, i) => {
      const day = i + 1;
      // Directly map completed-task count to a fixed pixel height.
      // 0 tasks = 5px, 1/8 = ~29px, 2/8 = ~59px ... 8/8 = 235px.
      const barHeight = count === 0 ? 5 : Math.max(8, Math.round((count / totalHabits) * chartHeight));
      const pct = Math.round((count / totalHabits) * 100);
      const isSelected = day === store.selectedHistoryDay;
      return `<div class="history-day" title="${MONTHS[store.selectedMonth]} ${day}: ${count}/${totalHabits} habits completed (${Math.round(pct)}%)">
        <div class="history-bar-wrap">
          <button class="history-bar ${isSelected ? "selected" : ""}" data-history-day="${day}" style="height:${barHeight}px" aria-label="Show details for day ${day}"></button>
        </div>
        <span class="history-label">${day}</span>
      </div>`;
    })
    .join("");

  const selectedDateStr = dateKey(store.selectedYear, store.selectedMonth, store.selectedHistoryDay);
  watchHistoryDayTelemetry(selectedDateStr, changedDate => {
    if (changedDate === dateKey(store.selectedYear, store.selectedMonth, store.selectedHistoryDay)) {
      renderDayDetails(store.selectedHistoryDay);
    }
  });

  renderDayDetails(store.selectedHistoryDay);
}
