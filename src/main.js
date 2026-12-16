import {
  addHabitItem,
  autoLockExpiredDays,
  createDefaultState,
  isDayLocked,
  lockDay,
  markDirty,
  normalizeRule,
  normalizeState,
  removeHabitItem,
  setValue,
  store,
  syncHabitsArray,
  toast,
  todayDateKey
} from "./state/store.js";
import { createCloudDayLock, loadTelemetryDateRange, saveNow, saveRpcSyncSetting, watchHistoryDayTelemetry } from "./services/storage.js";
import { applyTodayTelemetryRules } from "./services/telemetryRules.js";
import { initAuth } from "./ui/auth.js";
import { renderDashboard, renderMonthHistory } from "./ui/dashboard.js";
import { recentDateKeys, renderHistory } from "./ui/history.js";
import { renderSettings } from "./ui/settings.js";
import { renderTracker } from "./ui/tracker.js";

function activePageId() {
  const active = document.querySelector(".page.active");
  return active ? active.id : "dashboard";
}

let renderQueued = false;
let pendingScope = "full";

function renderActive(scope = "full") {
  const page = activePageId();
  if (scope === "full" || page === "dashboard") {
    renderDashboard();
    renderMonthHistory();
  }
  if ((scope === "full" && page === "history") || scope === "history") {
    renderHistory();
  }
  if ((scope === "full" && page === "tracker") || scope === "tracker") {
    renderTracker(() => scheduleRender("tracker"));
  }
  if ((scope === "full" && page === "settings") || scope === "settings") {
    renderSettings();
  }
}

function selectHistoryDate(dateStr) {
  store.selectedHistoryDate = dateStr;
  store.selectedPieKey = null;
  renderHistory();
  watchHistoryDayTelemetry(dateStr, () => {
    if (activePageId() === "history") renderHistory();
  });
  loadTelemetryDateRange(recentDateKeys(dateStr, 14)).then(() => {
    if (activePageId() === "history") renderHistory();
  });
}

function stepHistoryDate(dateStr, deltaDays) {
  const [y, m, d] = dateStr.split("-").map(Number);
  const dt = new Date(y, (m || 1) - 1, d || 1);
  dt.setDate(dt.getDate() + deltaDays);
  return `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
}

export function scheduleRender(scope = "full") {
  if (scope === "full") pendingScope = "full";
  else if (pendingScope !== "full") pendingScope = scope;
  if (renderQueued) return;
  renderQueued = true;
  requestAnimationFrame(() => {
    renderQueued = false;
    const scopeToRender = pendingScope;
    pendingScope = "full";
    renderActive(scopeToRender);
  });
}

// Delegated events replace hundreds of short-lived listeners.
document.getElementById("dueList").addEventListener("change", e => {
  const x = e.target.closest("[data-today]");
  if (!x) return;
  const ok = setValue(store.now.getFullYear(), store.now.getMonth(), +x.dataset.today, store.now.getDate(), x.checked);
  if (!ok) {
    x.checked = !x.checked;
    toast("Today is locked and cannot be edited");
    return;
  }
  scheduleRender("dashboard");
});

const lockDayBtn = document.getElementById("lockDayBtn");
if (lockDayBtn) {
  lockDayBtn.addEventListener("click", async () => {
    const y = store.now.getFullYear();
    const m = store.now.getMonth();
    const d = store.now.getDate();
    if (isDayLocked(y, m, d)) return;
    if (!confirm("Lock today's progress? Once locked, today's habits cannot be edited until tomorrow.")) return;
    const { record, isNew } = lockDay(y, m, d, false);
    if (isNew) {
      await saveNow();
      await createCloudDayLock(record);
      const fishWord = record.remaining === 1 ? "fish" : "fishes";
      toast(`Day locked! Done for the day with ${record.remaining} ${fishWord} left in aquarium.`);
      scheduleRender("full");
    }
  });
}

document.getElementById("tableBody").addEventListener("change", e => {
  const c = e.target.closest(".check");
  if (!c) return;
  const ok = setValue(store.selectedYear, store.selectedMonth, +c.dataset.h, +c.dataset.d, c.checked);
  if (!ok) {
    c.checked = !c.checked;
    toast("Locked days cannot be edited");
    return;
  }
  scheduleRender("tracker");
});

document.getElementById("historyChart").addEventListener("click", e => {
  const bar = e.target.closest("[data-history-day]");
  if (!bar) return;
  store.selectedHistoryDay = +bar.dataset.historyDay;
  renderMonthHistory();
});

const habitEditor = document.getElementById("habitEditor");
habitEditor.addEventListener("change", e => {
  const nameInput = e.target.closest(".habit-input");
  if (nameInput) {
    const idx = +nameInput.dataset.i;
    if (store.state.habitConfigs[idx]) {
      store.state.habitConfigs[idx].name = nameInput.value.trim() || "Unnamed habit";
      syncHabitsArray();
      markDirty();
      scheduleRender("settings");
    }
    return;
  }

  const ruleSelect = e.target.closest("[data-rule-type]");
  if (ruleSelect) {
    const idx = +ruleSelect.dataset.ruleType;
    const cfg = store.state.habitConfigs[idx];
    if (!cfg) return;
    const minsInput = habitEditor.querySelector(`[data-rule-mins="${idx}"]`);
    if (ruleSelect.value === "none") {
      cfg.rule = null;
      if (minsInput) minsInput.disabled = true;
    } else {
      const mins = Math.max(1, Math.min(1440, Number(minsInput?.value) || 60));
      cfg.rule = normalizeRule({ type: ruleSelect.value, minutes: mins });
      if (minsInput) minsInput.disabled = false;
    }
    if (store.todayTelemetry && store.state.settings?.rpcSyncEnabled) {
      applyTodayTelemetryRules(store.todayTelemetry);
    }
    markDirty();
    scheduleRender("full");
    return;
  }

  const minsField = e.target.closest("[data-rule-mins]");
  if (minsField) {
    const idx = +minsField.dataset.ruleMins;
    const cfg = store.state.habitConfigs[idx];
    if (!cfg || !cfg.rule) return;
    cfg.rule = normalizeRule({
      type: cfg.rule.type,
      minutes: Math.max(1, Math.min(1440, Number(minsField.value) || 60))
    });
    if (store.todayTelemetry && store.state.settings?.rpcSyncEnabled) {
      applyTodayTelemetryRules(store.todayTelemetry);
    }
    markDirty();
    scheduleRender("full");
  }
});

habitEditor.addEventListener("click", e => {
  const delBtn = e.target.closest("[data-delete-habit]");
  if (!delBtn) return;
  const idx = +delBtn.dataset.deleteHabit;
  if (removeHabitItem(idx)) {
    scheduleRender("full");
    toast("Habit removed");
  }
});

const rpcSyncToggle = document.getElementById("rpcSyncToggle");
if (rpcSyncToggle) {
  rpcSyncToggle.addEventListener("change", async e => {
    const enabled = Boolean(e.target.checked);
    await saveRpcSyncSetting(enabled);
    if (enabled && store.todayTelemetry) {
      applyTodayTelemetryRules(store.todayTelemetry);
    }
    scheduleRender("full");
    toast(enabled ? "Smart-RPC sync enabled" : "Smart-RPC sync paused");
  });
}

const copyUidBtn = document.getElementById("copyUidBtn");
if (copyUidBtn) {
  copyUidBtn.addEventListener("click", async () => {
    const uid = store.currentUser?.uid;
    if (!uid) return;
    try {
      await navigator.clipboard.writeText(uid);
      toast("Firebase UID copied");
    } catch {
      toast(`UID: ${uid}`);
    }
  });
}

const trackerPage = document.getElementById("tracker");
if (trackerPage) {
  trackerPage.addEventListener("click", e => {
    const inspectBtn = e.target.closest("[data-inspect-habit]");
    if (!inspectBtn) return;
    store.selectedTrackerHabit = +inspectBtn.dataset.inspectHabit;
    renderTracker(() => scheduleRender("tracker"));
  });
}

const historyPage = document.getElementById("history");
if (historyPage) {
  historyPage.addEventListener("click", e => {
    const sliceEl = e.target.closest("[data-slice-key]");
    if (sliceEl) {
      store.selectedPieKey = sliceEl.dataset.sliceKey;
      renderHistory();
      return;
    }
    const modeBtn = e.target.closest("[data-pie-mode]");
    if (modeBtn) {
      store.historyPieMode = modeBtn.dataset.pieMode;
      store.selectedPieKey = null;
      renderHistory();
      return;
    }
    const pickBtn = e.target.closest("[data-history-pick]");
    if (pickBtn) {
      selectHistoryDate(pickBtn.dataset.historyPick);
      return;
    }
    if (e.target.closest("#historyPrevBtn")) {
      selectHistoryDate(stepHistoryDate(store.selectedHistoryDate || todayDateKey(), -1));
      return;
    }
    if (e.target.closest("#historyNextBtn")) {
      selectHistoryDate(stepHistoryDate(store.selectedHistoryDate || todayDateKey(), 1));
      return;
    }
    if (e.target.closest("#historyTodayBtn")) {
      selectHistoryDate(todayDateKey());
    }
  });
  historyPage.addEventListener("change", e => {
    const dateInput = e.target.closest("#historyDateInput");
    if (dateInput && dateInput.value) {
      selectHistoryDate(dateInput.value);
    }
  });
}

document.querySelectorAll("[data-page]").forEach(b => {
  b.onclick = () => {
    document.querySelectorAll("[data-page]").forEach(x => x.classList.remove("active"));
    document.querySelectorAll(".page").forEach(x => x.classList.remove("active"));
    b.classList.add("active");
    document.getElementById(b.dataset.page).classList.add("active");
    if (b.dataset.page === "history") {
      selectHistoryDate(store.selectedHistoryDate || todayDateKey());
    } else {
      renderActive(b.dataset.page);
    }
  };
});

document.getElementById("todayBtn").onclick = () => {
  store.selectedMonth = store.now.getMonth();
  store.selectedYear = store.now.getFullYear();
  store.selectedHistoryDay = store.now.getDate();
  scheduleRender("full");
};

document.getElementById("addHabit").onclick = () => {
  addHabitItem("New habit");
  scheduleRender("full");
  toast("New habit added");
};

document.getElementById("exportBtn").onclick = () => {
  saveNow();
  const a = document.createElement("a");
  const blob = new Blob([JSON.stringify(store.state, null, 2)], { type: "application/json" });
  a.href = URL.createObjectURL(blob);
  a.download = "habitly-backup.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  toast("Backup exported");
};

document.getElementById("importFile").onchange = e => {
  const f = e.target.files[0];
  if (!f) return;
  const r = new FileReader();
  r.onload = () => {
    try {
      const x = JSON.parse(r.result);
      if (!Array.isArray(x.habits) || !x.data) throw new Error("Invalid backup");
      store.state = normalizeState(x);
      store.dirty = true;
      saveNow();
      scheduleRender("full");
      toast("Backup restored");
    } catch {
      toast("That file isn't a valid Habitly backup");
    }
  };
  r.readAsText(f);
};

document.getElementById("resetBtn").onclick = () => {
  if (confirm("Delete every habit and every completion record?")) {
    store.state = createDefaultState();
    store.dirty = true;
    saveNow();
    scheduleRender("full");
    toast("Everything reset");
  }
};

// Required cloud autosave cadence: every 15 seconds + automatic midnight rollover refresh.
setInterval(() => {
  const currentKey = todayDateKey();
  if (new Date().getDate() !== store.now.getDate() || currentKey !== store.lastActiveDate) {
    store.now = new Date();
    store.lastActiveDate = todayDateKey();
    const newLocks = autoLockExpiredDays();
    if (newLocks.length) {
      Promise.all(newLocks.map(r => createCloudDayLock(r)));
    }
    scheduleRender("full");
  }
  if (store.dirty) saveNow();
}, 15000);
window.addEventListener("pagehide", () => {
  if (store.dirty) saveNow();
});

initAuth({
  onAppReady: () => {
    renderDashboard();
    renderMonthHistory();
    renderHistory();
    renderTracker(() => scheduleRender("tracker"));
    renderSettings();
    loadTelemetryDateRange(recentDateKeys(todayDateKey(), 14)).then(() => {
      if (activePageId() === "history") renderHistory();
    });
  },
  onTelemetryUpdate: () => {
    scheduleRender("full");
  },
  onSettingsSync: () => {
    scheduleRender("full");
  }
});

// The dashboard stays inaccessible until Firebase Auth AND Firestore are both ready.
renderDashboard();
renderMonthHistory();
