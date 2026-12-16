import {
  MONTHS,
  daysInMonth,
  escapeHTML,
  getValue,
  habitDescriptiveStats,
  isDayLocked,
  selectedStats,
  store
} from "../state/store.js";

function renderTrackerSummary(days, s) {
  const summaryEl = document.getElementById("trackerSummary");
  if (!summaryEl) return;
  const habits = store.state.habitConfigs || [];
  const totalCells = days * Math.max(1, habits.length);
  const consistency = habits.length ? Math.round((s.done / totalCells) * 100) : 0;

  let bestName = "—";
  let bestPct = -1;
  let lowName = "—";
  let lowPct = 101;

  habits.forEach((h, idx) => {
    const pct = days ? Math.round((s.perHabit[idx] / days) * 100) : 0;
    if (pct > bestPct) {
      bestPct = pct;
      bestName = h.name;
    }
    if (pct < lowPct) {
      lowPct = pct;
      lowName = h.name;
    }
  });

  const perfectDays = habits.length
    ? s.daily.filter(v => v >= habits.length).length
    : 0;

  summaryEl.innerHTML = `
    <div class="stat"><div class="stat-row">Monthly consistency <span class="badge-icon bi1">✓</span></div><div class="big">${consistency}%</div><div class="small">${s.done} of ${totalCells} checkmarks</div></div>
    <div class="stat"><div class="stat-row">Strongest habit <span class="badge-icon bi3">⚡</span></div><div class="big">${bestPct >= 0 ? `${bestPct}%` : "0%"}</div><div class="small">${escapeHTML(bestName)}</div></div>
    <div class="stat"><div class="stat-row">Needs attention <span class="badge-icon bi2">◷</span></div><div class="big">${lowPct <= 100 ? `${lowPct}%` : "0%"}</div><div class="small">${escapeHTML(lowName)}</div></div>
    <div class="stat"><div class="stat-row">Perfect days <span class="badge-icon bi4">★</span></div><div class="big">${perfectDays}</div><div class="small">100% habits completed</div></div>
  `;
}

function renderHabitDeepDive() {
  const el = document.getElementById("trackerDeepDive");
  if (!el) return;
  const habits = store.state.habitConfigs || [];
  if (!habits.length) {
    el.innerHTML = `<div class="empty-day">Add a habit in Settings to inspect its streak and consistency breakdown.</div>`;
    return;
  }

  let idx = Number(store.selectedTrackerHabit || 0);
  if (idx < 0 || idx >= habits.length) idx = 0;
  store.selectedTrackerHabit = idx;

  const habit = habits[idx];
  const st = habitDescriptiveStats(idx);
  const ruleLabel = habit.rule
    ? habit.rule.type === "focus_min"
      ? `Auto: Focus ≥ ${habit.rule.minutes}m`
      : `Auto: Gaming < ${habit.rule.minutes}m`
    : "Manual daily habit";

  const pills = habits
    .map(
      (h, i) =>
        `<button type="button" class="day-pill ${i === idx ? "active" : ""}" data-inspect-habit="${i}">${escapeHTML(h.name)}</button>`
    )
    .join("");

  const strip = st.pattern
    .map(
      p =>
        `<div class="heat-cell ${p.done ? "done" : p.weekend ? "wknd" : ""}" title="Day ${p.day}: ${p.done ? "Completed" : "Missed"}"><span>${p.day}</span></div>`
    )
    .join("");

  el.innerHTML = `
    <div class="head">
      <div>
        <div class="title">Deep-Dive: ${escapeHTML(habit.name)}</div>
        <div class="sub">${escapeHTML(ruleLabel)} • ${st.doneDays} completed, ${st.missedDays} missed in ${MONTHS[store.selectedMonth]} ${store.selectedYear}</div>
      </div>
      <span class="telemetry-pill">${st.ratePct}% rate</span>
    </div>
    <div class="history-pills" style="margin-bottom:14px">${pills}</div>
    <div class="deep-dive-metrics">
      <div class="dd-box"><span>Active streak</span><strong>${st.currentStreak}d</strong></div>
      <div class="dd-box"><span>Best month streak</span><strong>${st.bestStreak}d</strong></div>
      <div class="dd-box"><span>Weekday rate</span><strong>${st.weekdayRate}%</strong></div>
      <div class="dd-box"><span>Weekend rate</span><strong>${st.weekendRate}%</strong></div>
      <div class="dd-box"><span>Last completed</span><strong>${st.lastDoneDay ? `Day ${st.lastDoneDay}` : "None yet"}</strong></div>
    </div>
    <div class="section-subtitle" style="margin-top:14px">31-Day completion pattern (tap a habit row or pill above to switch)</div>
    <div class="heat-strip">${strip}</div>
  `;
}

export function renderSelectors(onSelectChange) {
  const ms = document.getElementById("monthSelect");
  const ys = document.getElementById("yearSelect");
  if (!ms || !ys) return;

  ms.innerHTML = MONTHS.map(
    (m, i) => `<option value="${i}" ${i === store.selectedMonth ? "selected" : ""}>${m}</option>`
  ).join("");
  ys.innerHTML = [store.selectedYear - 1, store.selectedYear, store.selectedYear + 1, store.selectedYear + 2]
    .map(y => `<option value="${y}" ${y === store.selectedYear ? "selected" : ""}>${y}</option>`)
    .join("");

  ms.onchange = () => {
    store.selectedMonth = +ms.value;
    if (onSelectChange) onSelectChange();
  };
  ys.onchange = () => {
    store.selectedYear = +ys.value;
    if (onSelectChange) onSelectChange();
  };
}

export function renderTracker(onSelectChange) {
  renderSelectors(onSelectChange);
  const days = daysInMonth(store.selectedYear, store.selectedMonth);
  let head = "<tr><th>Habit</th>";
  for (let d = 1; d <= days; d++) {
    const date = new Date(store.selectedYear, store.selectedMonth, d);
    const locked = isDayLocked(store.selectedYear, store.selectedMonth, d);
    const cls =
      (date.getDay() === 0 || date.getDay() === 6 ? "weekend " : "") +
      (locked ? "locked-col " : "") +
      (store.selectedYear === store.now.getFullYear() &&
      store.selectedMonth === store.now.getMonth() &&
      d === store.now.getDate()
        ? "today-col"
        : "");
    head += `<th class="${cls}" title="${locked ? "Locked (cannot be edited)" : "Editable"}">${d}${locked ? "<span class=\"col-lock\">🔒</span>" : ""}</th>`;
  }
  head += "<th>Month</th></tr>";
  document.getElementById("tableHead").innerHTML = head;

  let body = "";
  const s = selectedStats();
  store.state.habitConfigs.forEach((habit, i) => {
    const selectedCls = i === store.selectedTrackerHabit ? "selected-habit-row" : "";
    body += `<tr class="${selectedCls}"><td><button type="button" class="habit-row-btn" data-inspect-habit="${i}">${escapeHTML(habit.name)}</button></td>`;
    for (let d = 1; d <= days; d++) {
      const date = new Date(store.selectedYear, store.selectedMonth, d);
      const locked = isDayLocked(store.selectedYear, store.selectedMonth, d);
      const checked = getValue(store.selectedYear, store.selectedMonth, i, d);
      const cellCls = (date.getDay() === 0 || date.getDay() === 6 ? "weekend " : "") + (locked ? "locked-col" : "");
      body += `<td class="${cellCls}"><input class="check" type="checkbox" data-h="${i}" data-d="${d}" ${checked ? "checked" : ""} ${locked ? "disabled title=\"Locked day\"" : ""}></td>`;
    }
    body += `<td class="rate">${Math.round((s.perHabit[i] / days) * 100)}%</td></tr>`;
  });
  document.getElementById("tableBody").innerHTML = body;

  renderTrackerSummary(days, s);
  renderHabitDeepDive();
}
