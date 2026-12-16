import {
  escapeHTML,
  getValue,
  inferAppCategory,
  store,
  todayDateKey
} from "../state/store.js";

const CAT_COLORS = {
  focus: "#255d46",
  gaming: "#d47da6",
  other: "#5d8fcb"
};

const APP_COLORS = [
  "#255d46", "#5d8fcb", "#d47da6", "#e09f3e", "#4f9b72", "#6c757d", "#173e2f"
];

function fmtDuration(mins) {
  const m = Number(mins || 0);
  if (m >= 60) {
    const hrs = Math.floor(m / 60);
    const rem = Math.round(m % 60);
    return `${hrs}h ${rem}m`;
  }
  return `${m.toFixed(1)}m`;
}

function shiftDateStr(dateStr, deltaDays) {
  const [y, m, d] = dateStr.split("-").map(Number);
  const dt = new Date(y, (m || 1) - 1, d || 1);
  dt.setDate(dt.getDate() + deltaDays);
  return `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
}

export function recentDateKeys(anchorDate, count = 14) {
  const out = [];
  for (let i = count - 1; i >= 0; i--) {
    out.push(shiftDateStr(anchorDate, -i));
  }
  return out;
}

function buildPieSlices(tel, mode) {
  const focus = Number(tel?.focusMinutes || 0);
  const gaming = Number(tel?.gamingMinutes || 0);
  const other = Number(tel?.otherMinutes || 0);
  if (mode === "apps") {
    const entries = Object.entries(tel?.apps || {})
      .map(([name, val]) => [name, Number(val || 0)])
      .filter(([, val]) => val > 0)
      .sort((a, b) => b[1] - a[1]);
    const top = entries.slice(0, 6);
    const rest = entries.slice(6).reduce((acc, [, v]) => acc + v, 0);
    const slices = top.map(([name, val], i) => ({
      key: name,
      label: name,
      value: val,
      color: APP_COLORS[i % APP_COLORS.length],
      category: inferAppCategory(name, tel?.appCategories)
    }));
    if (rest > 0.01) {
      slices.push({
        key: "__other_apps__",
        label: "Remaining apps",
        value: rest,
        color: APP_COLORS[6],
        category: "other"
      });
    }
    return slices;
  }
  return [
    { key: "focus", label: "Focus & Deep Work", value: focus, color: CAT_COLORS.focus, category: "focus" },
    { key: "gaming", label: "Gaming", value: gaming, color: CAT_COLORS.gaming, category: "gaming" },
    { key: "other", label: "Other & Media", value: other, color: CAT_COLORS.other, category: "other" }
  ].filter(s => s.value > 0);
}

function renderPieSvg(slices, selectedKey) {
  const total = slices.reduce((acc, s) => acc + s.value, 0);
  if (total <= 0) {
    return `
      <svg class="pie-svg" viewBox="0 0 240 240" aria-label="No screen time recorded">
        <circle cx="120" cy="120" r="82" fill="none" stroke="#edf1ec" stroke-width="34"></circle>
        <text x="120" y="116" text-anchor="middle" font-size="16" font-weight="700" fill="#78817b">No data</text>
        <text x="120" y="136" text-anchor="middle" font-size="11" fill="#78817b">Pick another day</text>
      </svg>`;
  }

  const r = 82;
  const cx = 120;
  const cy = 120;
  let angle = -Math.PI / 2;
  const paths = [];

  for (const s of slices) {
    const frac = s.value / total;
    const sweep = frac * Math.PI * 2;
    const start = angle;
    const end = angle + sweep;
    angle = end;

    const isSelected = s.key === selectedKey;
    const mid = start + sweep / 2;
    const tx = isSelected ? Math.cos(mid) * 7 : 0;
    const ty = isSelected ? Math.sin(mid) * 7 : 0;

    if (slices.length === 1 || frac >= 0.999) {
      paths.push(`
        <circle
          class="pie-slice ${isSelected ? "selected" : ""}"
          data-slice-key="${escapeHTML(s.key)}"
          cx="${cx + tx}" cy="${cy + ty}" r="${r}"
          fill="none" stroke="${s.color}" stroke-width="${isSelected ? 40 : 34}"
        />`);
      continue;
    }

    const x1 = cx + Math.cos(start) * r + tx;
    const y1 = cy + Math.sin(start) * r + ty;
    const x2 = cx + Math.cos(end) * r + tx;
    const y2 = cy + Math.sin(end) * r + ty;
    const largeArc = sweep > Math.PI ? 1 : 0;

    paths.push(`
      <path
        class="pie-slice ${isSelected ? "selected" : ""}"
        data-slice-key="${escapeHTML(s.key)}"
        d="M ${x1.toFixed(2)} ${y1.toFixed(2)} A ${r} ${r} 0 ${largeArc} 1 ${x2.toFixed(2)} ${y2.toFixed(2)}"
        fill="none" stroke="${s.color}" stroke-width="${isSelected ? 40 : 34}"
        stroke-linecap="butt"
      />`);
  }

  return `
    <svg class="pie-svg" viewBox="0 0 240 240" role="img" aria-label="Screen time distribution">
      ${paths.join("")}
      <text x="120" y="114" text-anchor="middle" font-size="18" font-weight="800" fill="#173e2f">${escapeHTML(fmtDuration(total))}</text>
      <text x="120" y="135" text-anchor="middle" font-size="11" font-weight="600" fill="#78817b">Total screen time</text>
    </svg>`;
}

export function renderHistory() {
  const root = document.getElementById("history");
  if (!root) return;

  const today = todayDateKey();
  if (!store.selectedHistoryDate) store.selectedHistoryDate = today;
  const dateStr = store.selectedHistoryDate;
  const [y, m, d] = dateStr.split("-").map(Number);
  const tel = store.telemetryByDate[dateStr] || (dateStr === today ? store.todayTelemetry : null) || {};
  const focus = Number(tel.focusMinutes || 0);
  const gaming = Number(tel.gamingMinutes || 0);
  const other = Number(tel.otherMinutes || 0);
  const totalMins = focus + gaming + other;

  const habitTotal = store.state.habitConfigs.length;
  const habitsDone = store.state.habitConfigs.reduce(
    (n, _, idx) => n + (getValue(y, (m || 1) - 1, idx, d || 1) ? 1 : 0),
    0
  );

  const slices = buildPieSlices(tel, store.historyPieMode);
  if (!slices.some(s => s.key === store.selectedPieKey)) {
    store.selectedPieKey = slices.length ? slices[0].key : null;
  }
  const activeSlice = slices.find(s => s.key === store.selectedPieKey) || null;

  // Quick 7 recent day pills
  const pills = [];
  for (let i = 6; i >= 0; i--) {
    const dk = shiftDateStr(today, -i);
    const label = i === 0 ? "Today" : dk.slice(5);
    pills.push(
      `<button type="button" class="day-pill ${dk === dateStr ? "active" : ""}" data-history-pick="${dk}">${label}</button>`
    );
  }

  // Breakdown apps & logs for active slice
  const appCategories = tel.appCategories || {};
  const allApps = Object.entries(tel.apps || {})
    .map(([name, val]) => ({
      name,
      mins: Number(val || 0),
      category: inferAppCategory(name, appCategories)
    }))
    .filter(a => a.mins > 0)
    .sort((a, b) => b.mins - a.mins);

  let sectionApps = allApps;
  let sectionTitle = "No screen time logged";
  let sectionSub = "Select a day with Smart-RPC activity or click a chart slice.";
  let badgeStyle = "";

  if (activeSlice) {
    const pct = totalMins > 0 ? Math.round((activeSlice.value / totalMins) * 100) : 0;
    sectionTitle = activeSlice.label;
    sectionSub = `${fmtDuration(activeSlice.value)} • ${pct}% of total day`;
    badgeStyle = `background:${activeSlice.color};color:#fff;`;
    if (store.historyPieMode === "categories") {
      sectionApps = allApps.filter(a => a.category === activeSlice.key);
    } else if (activeSlice.key !== "__other_apps__") {
      sectionApps = allApps.filter(a => a.name === activeSlice.key);
    }
  }

  const allLogs = Array.isArray(tel.logs) ? tel.logs : [];
  const filteredLogs = activeSlice
    ? allLogs.filter(entry => {
        if (store.historyPieMode === "categories") {
          return (entry.category || inferAppCategory(entry.app, appCategories)) === activeSlice.key;
        }
        if (activeSlice.key === "__other_apps__") return true;
        return entry.app === activeSlice.key;
      })
    : allLogs;
  const recentLogs = filteredLogs.slice(-30).reverse();

  // 14-day trend bars
  const keys14 = recentDateKeys(dateStr, 14);
  const max14 = Math.max(
    1,
    ...keys14.map(k => {
      const t = store.telemetryByDate[k] || {};
      return Number(t.focusMinutes || 0) + Number(t.gamingMinutes || 0) + Number(t.otherMinutes || 0);
    })
  );

  const trendHtml = keys14
    .map(k => {
      const t = store.telemetryByDate[k] || {};
      const f = Number(t.focusMinutes || 0);
      const g = Number(t.gamingMinutes || 0);
      const o = Number(t.otherMinutes || 0);
      const sum = f + g + o;
      const fH = Math.round((f / max14) * 120);
      const gH = Math.round((g / max14) * 120);
      const oH = Math.round((o / max14) * 120);
      return `
        <button type="button" class="trend-col ${k === dateStr ? "active" : ""}" data-history-pick="${k}" title="${k}: ${fmtDuration(sum)}">
          <div class="trend-stack">
            <span class="seg-other" style="height:${oH}px"></span>
            <span class="seg-gaming" style="height:${gH}px"></span>
            <span class="seg-focus" style="height:${fH}px"></span>
          </div>
          <span class="trend-lbl">${k.slice(5)}</span>
        </button>`;
    })
    .join("");

  root.innerHTML = `
    <div class="tracker-top">
      <div>
        <h2>Usage &amp; Screen-Time History</h2>
        <p>Inspect previous days' screen time, category shares, apps used, and session activity logs.</p>
      </div>
      <div class="controls">
        <button type="button" id="historyPrevBtn">‹ Prev</button>
        <input type="date" id="historyDateInput" value="${dateStr}">
        <button type="button" id="historyNextBtn">Next ›</button>
        <button type="button" id="historyTodayBtn">Today</button>
      </div>
    </div>

    <div class="history-pills">${pills.join("")}</div>

    <div class="stats history-kpis">
      <div class="stat"><div class="stat-row">Total screen time <span class="badge-icon bi1">◔</span></div><div class="big">${escapeHTML(fmtDuration(totalMins))}</div><div class="small">${dateStr === today ? "live today" : dateStr}</div></div>
      <div class="stat"><div class="stat-row">Focus &amp; Work <span class="badge-icon bi3">⚡</span></div><div class="big">${escapeHTML(fmtDuration(focus))}</div><div class="small">IDEs, Blender &amp; productivity</div></div>
      <div class="stat"><div class="stat-row">Gaming <span class="badge-icon bi2">◈</span></div><div class="big">${escapeHTML(fmtDuration(gaming))}</div><div class="small">Detected games</div></div>
      <div class="stat"><div class="stat-row">Other / Media <span class="badge-icon bi4">♫</span></div><div class="big">${escapeHTML(fmtDuration(other))}</div><div class="small">Browsers &amp; media</div></div>
      <div class="stat"><div class="stat-row">Habits completed <span class="badge-icon bi1">✓</span></div><div class="big">${habitsDone}/${habitTotal}</div><div class="small">completed on this date</div></div>
    </div>

    <div class="history-split">
      <div class="card">
        <div class="head">
          <div>
            <div class="title">Screen-time distribution</div>
            <div class="sub">Click any pie slice or legend item to inspect its apps &amp; logs.</div>
          </div>
          <div class="mode-switch">
            <button type="button" class="mode-btn ${store.historyPieMode === "categories" ? "active" : ""}" data-pie-mode="categories">Categories</button>
            <button type="button" class="mode-btn ${store.historyPieMode === "apps" ? "active" : ""}" data-pie-mode="apps">Top Apps</button>
          </div>
        </div>
        <div class="pie-wrap" id="historyPieWrap">
          ${renderPieSvg(slices, store.selectedPieKey)}
          <div class="pie-legend">
            ${
              slices.length
                ? slices
                    .map(s => {
                      const pct = totalMins > 0 ? Math.round((s.value / totalMins) * 100) : 0;
                      return `
                        <button type="button" class="legend-item ${s.key === store.selectedPieKey ? "active" : ""}" data-slice-key="${escapeHTML(s.key)}">
                          <span class="legend-dot" style="background:${s.color}"></span>
                          <span class="legend-name">${escapeHTML(s.label)}</span>
                          <span class="legend-val">${escapeHTML(fmtDuration(s.value))} (${pct}%)</span>
                        </button>`;
                    })
                    .join("")
                : `<div class="empty-day">No tracked desktop usage on ${dateStr}.</div>`
            }
          </div>
        </div>
      </div>

      <div class="card">
        <div class="head">
          <div>
            <div class="title">${escapeHTML(sectionTitle)}</div>
            <div class="sub">${escapeHTML(sectionSub)}</div>
          </div>
          ${activeSlice ? `<span class="telemetry-pill" style="${badgeStyle}">${escapeHTML(activeSlice.category.toUpperCase())}</span>` : ""}
        </div>
        <div class="section-subtitle">Apps in this section</div>
        <div class="section-apps-list">
          ${
            sectionApps.length
              ? sectionApps
                  .map(a => {
                    const maxApp = Math.max(1, sectionApps[0].mins);
                    const w = Math.max(5, Math.round((a.mins / maxApp) * 100));
                    return `
                      <div class="app-usage-row">
                        <div class="app-usage-top">
                          <strong>${escapeHTML(a.name)}</strong>
                          <span>${escapeHTML(fmtDuration(a.mins))}</span>
                        </div>
                        <div class="bar-track"><div class="bar-fill" style="width:${w}%;background:${activeSlice ? activeSlice.color : "#255d46"}"></div></div>
                      </div>`;
                  })
                  .join("")
              : `<div class="empty-day">No per-app breakdown in this section for ${dateStr}.</div>`
          }
        </div>
        <div class="section-subtitle" style="margin-top:16px">Activity &amp; session logs</div>
        <div class="logs-scroll">
          ${
            recentLogs.length
              ? recentLogs
                  .map(
                    entry => `
                    <div class="log-item">
                      <span class="log-time">${escapeHTML(entry.time || "--:--")}</span>
                      <span class="log-app">${escapeHTML(entry.app || "App")}</span>
                      <span class="log-dur">${escapeHTML(fmtDuration(entry.minutes || 0))}</span>
                      ${entry.title ? `<span class="log-title">${escapeHTML(entry.title)}</span>` : ""}
                    </div>`
                  )
                  .join("")
              : `<div class="empty-day">Detailed session timestamps appear automatically as Smart-RPC tracks activity.</div>`
          }
        </div>
      </div>
    </div>

    <div class="card" style="margin-top:20px">
      <div class="head">
        <div>
          <div class="title">Last 14 days screen-time trend</div>
          <div class="sub">Click any day bar to inspect its breakdown. Green = Focus, Pink = Gaming, Blue = Other.</div>
        </div>
      </div>
      <div class="trend-bars">${trendHtml}</div>
    </div>
  `;
}
