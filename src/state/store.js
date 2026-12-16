export const MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December"
];

export const DEFAULT_HABITS = [
  "Read for 30 minutes",
  "Workout",
  "Drink enough water",
  "Study / deep work",
  "Go outside",
  "Sleep on time",
  "Practice a skill",
  "Journal"
];

const nowInit = new Date();

export const store = {
  state: createDefaultState(),
  currentUser: null,
  cloudReady: false,
  authReady: false,
  now: nowInit,
  lastActiveDate: `${nowInit.getFullYear()}-${String(nowInit.getMonth() + 1).padStart(2, "0")}-${String(nowInit.getDate()).padStart(2, "0")}`,
  selectedMonth: nowInit.getMonth(),
  selectedYear: nowInit.getFullYear(),
  selectedHistoryDay: null,
  selectedHistoryDate: `${nowInit.getFullYear()}-${String(nowInit.getMonth() + 1).padStart(2, "0")}-${String(nowInit.getDate()).padStart(2, "0")}`,
  selectedPieKey: null,
  historyPieMode: "categories",
  selectedTrackerHabit: 0,
  dirty: false,
  todayTelemetry: null,
  telemetryByDate: {}
};

function makeHabitId(index) {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `h_${crypto.randomUUID().slice(0, 8)}`;
  }
  return `h_${index}_${Date.now().toString(36)}`;
}

export function normalizeRule(rule) {
  if (!rule || typeof rule !== "object") return null;
  const type = rule.type === "focus_min" || rule.type === "gaming_max" ? rule.type : null;
  if (!type) return null;
  const minutes = Math.max(1, Math.min(1440, Number(rule.minutes) || 60));
  return { type, minutes };
}

export function createDefaultHabitConfigs(names = DEFAULT_HABITS) {
  return names.map((name, idx) => ({
    id: `h_${idx}`,
    name: String(name || "Unnamed habit"),
    rule: null
  }));
}

export function createDefaultState() {
  const habitConfigs = createDefaultHabitConfigs();
  return {
    habits: habitConfigs.map(h => h.name),
    habitConfigs,
    data: {},
    lockedDays: {},
    settings: { rpcSyncEnabled: true },
    lastSaved: null
  };
}

/**
 * Safely migrate legacy index-based keys ("0-15") to stable habit-ID keys ("h_0-15")
 * while keeping all existing user completions intact.
 */
export function migrateLegacyHabitKeys(data, habitConfigs) {
  if (!data || typeof data !== "object" || !Array.isArray(habitConfigs)) return {};
  const nextData = {};
  for (const [mKey, bucket] of Object.entries(data)) {
    if (!bucket || typeof bucket !== "object") continue;
    const nextBucket = {};
    for (const [entryKey, val] of Object.entries(bucket)) {
      if (!val) continue;
      const legacyMatch = /^(\d+)-(\d+)$/.exec(entryKey);
      if (legacyMatch) {
        const idx = Number(legacyMatch[1]);
        const day = Number(legacyMatch[2]);
        const targetHabit = habitConfigs[idx];
        if (targetHabit) {
          nextBucket[`${targetHabit.id}-${day}`] = 1;
        } else {
          nextBucket[entryKey] = 1;
        }
      } else {
        nextBucket[entryKey] = 1;
      }
    }
    nextData[mKey] = nextBucket;
  }
  return nextData;
}

export function normalizeState(raw) {
  const rawHabits = Array.isArray(raw?.habits) && raw.habits.length ? raw.habits : [...DEFAULT_HABITS];
  let habitConfigs;
  if (Array.isArray(raw?.habitConfigs) && raw.habitConfigs.length) {
    habitConfigs = raw.habitConfigs.map((item, idx) => ({
      id: typeof item?.id === "string" && item.id.trim() ? item.id.trim() : `h_${idx}`,
      name: String(item?.name || rawHabits[idx] || "Unnamed habit"),
      rule: normalizeRule(item?.rule)
    }));
  } else {
    habitConfigs = rawHabits.map((name, idx) => ({
      id: `h_${idx}`,
      name: String(name || "Unnamed habit"),
      rule: null
    }));
  }

  const rawData = raw?.data && typeof raw.data === "object" ? raw.data : {};
  const migratedData = migrateLegacyHabitKeys(rawData, habitConfigs);
  const rpcSyncEnabled =
    typeof raw?.settings?.rpcSyncEnabled === "boolean" ? raw.settings.rpcSyncEnabled : true;

  const rawLocked = raw?.lockedDays && typeof raw.lockedDays === "object" ? raw.lockedDays : {};
  const lockedDays = {};
  for (const [dKey, info] of Object.entries(rawLocked)) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(dKey) || !info || typeof info !== "object") continue;
    lockedDays[dKey] = {
      date: dKey,
      lockedAt: String(info.lockedAt || new Date().toISOString()),
      done: Math.max(0, Number(info.done || 0)),
      total: Math.max(0, Number(info.total || 0)),
      remaining: Math.max(0, Number(info.remaining || 0)),
      habitsDone: Array.isArray(info.habitsDone) ? info.habitsDone.map(String) : [],
      autoLocked: Boolean(info.autoLocked)
    };
  }

  return {
    habits: habitConfigs.map(h => h.name),
    habitConfigs,
    data: migratedData,
    lockedDays,
    settings: { rpcSyncEnabled },
    lastSaved: raw?.lastSaved || null
  };
}

export function syncHabitsArray() {
  store.state.habits = store.state.habitConfigs.map(h => h.name);
}

export function addHabitItem(name = "New habit") {
  const id = makeHabitId(store.state.habitConfigs.length);
  store.state.habitConfigs.push({ id, name: String(name), rule: null });
  syncHabitsArray();
  markDirty();
}

export function removeHabitItem(index) {
  if (store.state.habitConfigs.length <= 1) return false;
  store.state.habitConfigs.splice(index, 1);
  syncHabitsArray();
  markDirty();
  return true;
}

export function daysInMonth(y, m) {
  return new Date(y, m + 1, 0).getDate();
}

export function monthKey(y = store.selectedYear, m = store.selectedMonth) {
  return `${y}-${String(m + 1).padStart(2, "0")}`;
}

export function dateKey(y, m, d) {
  return `${y}-${String(m + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
}

export function todayDateKey() {
  return dateKey(store.now.getFullYear(), store.now.getMonth(), store.now.getDate());
}

export function dataFor(y = store.selectedYear, m = store.selectedMonth) {
  const k = monthKey(y, m);
  if (!store.state.data[k]) store.state.data[k] = {};
  return store.state.data[k];
}

export function escapeHTML(s) {
  return String(s).replace(/[&<>"']/g, x => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#039;"
  }[x]));
}

export function markDirty() {
  store.dirty = true;
  if (store.cloudReady) {
    const saveEl = document.getElementById("saveStatus");
    const sideEl = document.getElementById("sideSave");
    if (saveEl) saveEl.textContent = "● Changes waiting to sync";
    if (sideEl) sideEl.textContent = "Autosave in progress";
  }
}

export function toast(text) {
  const el = document.getElementById("toast");
  if (!el) return;
  el.textContent = text;
  el.classList.add("show");
  setTimeout(() => el.classList.remove("show"), 2200);
}

export function dayAgeDays(y, m, d) {
  const todayMid = new Date(store.now.getFullYear(), store.now.getMonth(), store.now.getDate());
  const targetMid = new Date(y, m, d);
  return Math.floor((todayMid.getTime() - targetMid.getTime()) / 86400000);
}

export function isDayAutoLocked(y, m, d) {
  return dayAgeDays(y, m, d) > 1;
}

export function isDayManuallyLocked(y, m, d) {
  const dKey = dateKey(y, m, d);
  return Boolean(store.state.lockedDays && store.state.lockedDays[dKey]);
}

export function isDayLocked(y, m, d) {
  return isDayManuallyLocked(y, m, d) || isDayAutoLocked(y, m, d);
}

export function getLockInfo(y, m, d) {
  const dKey = dateKey(y, m, d);
  if (store.state.lockedDays && store.state.lockedDays[dKey]) {
    return store.state.lockedDays[dKey];
  }
  if (isDayAutoLocked(y, m, d)) {
    const configs = store.state.habitConfigs || [];
    let done = 0;
    const habitsDone = [];
    configs.forEach((h, idx) => {
      if (getValue(y, m, idx, d)) {
        done++;
        habitsDone.push(h.id);
      }
    });
    return {
      date: dKey,
      done,
      total: configs.length,
      remaining: Math.max(0, configs.length - done),
      habitsDone,
      autoLocked: true
    };
  }
  return null;
}

export function buildLockRecord(y, m, d, autoLocked = false) {
  const dKey = dateKey(y, m, d);
  const configs = store.state.habitConfigs || [];
  let done = 0;
  const habitsDone = [];
  configs.forEach((h, idx) => {
    if (getValue(y, m, idx, d)) {
      done++;
      habitsDone.push(h.id);
    }
  });
  return {
    date: dKey,
    lockedAt: new Date().toISOString(),
    done,
    total: configs.length,
    remaining: Math.max(0, configs.length - done),
    habitsDone,
    autoLocked: Boolean(autoLocked)
  };
}

export function lockDay(y, m, d, autoLocked = false) {
  const dKey = dateKey(y, m, d);
  if (!store.state.lockedDays) store.state.lockedDays = {};
  if (store.state.lockedDays[dKey]) {
    return { record: store.state.lockedDays[dKey], isNew: false };
  }
  const record = buildLockRecord(y, m, d, autoLocked);
  store.state.lockedDays[dKey] = record;
  markDirty();
  return { record, isNew: true };
}

export function autoLockExpiredDays(lookbackDays = 60) {
  const created = [];
  for (let delta = 2; delta <= lookbackDays; delta++) {
    const dt = new Date(store.now.getFullYear(), store.now.getMonth(), store.now.getDate() - delta);
    const y = dt.getFullYear();
    const m = dt.getMonth();
    const d = dt.getDate();
    const dKey = dateKey(y, m, d);
    if (!store.state.lockedDays?.[dKey]) {
      const mBucket = store.state.data?.[monthKey(y, m)];
      const hasAnyData = Boolean(mBucket && Object.keys(mBucket).some(k => k.endsWith(`-${d}`)));
      if (hasAnyData) {
        const res = lockDay(y, m, d, true);
        if (res.isNew) created.push(res.record);
      }
    }
  }
  return created;
}

export function getValue(y, m, habitIndex, day) {
  const bucket = store.state.data[monthKey(y, m)] || {};
  const cfg = store.state.habitConfigs[habitIndex];
  if (cfg && bucket[`${cfg.id}-${day}`]) return true;
  return !!bucket[`${habitIndex}-${day}`];
}

export function setValue(y, m, habitIndex, day, value) {
  if (isDayLocked(y, m, day)) return false;
  const bucket = dataFor(y, m);
  const cfg = store.state.habitConfigs[habitIndex];
  const key = cfg ? `${cfg.id}-${day}` : `${habitIndex}-${day}`;
  if (value) {
    bucket[key] = 1;
  } else {
    delete bucket[key];
  }
  if (cfg) {
    delete bucket[`${habitIndex}-${day}`];
  }
  markDirty();
  return true;
}

export function selectedStats() {
  const days = daysInMonth(store.selectedYear, store.selectedMonth);
  const daily = Array(days).fill(0);
  const perHabit = store.state.habitConfigs.map(() => 0);

  for (let h = 0; h < store.state.habitConfigs.length; h++) {
    for (let d = 1; d <= days; d++) {
      if (getValue(store.selectedYear, store.selectedMonth, h, d)) {
        daily[d - 1]++;
        perHabit[h]++;
      }
    }
  }
  return {
    days,
    daily,
    perHabit,
    done: perHabit.reduce((a, b) => a + b, 0)
  };
}

export function currentDayStats() {
  const todayD = store.now.getDate();
  const m = store.now.getMonth();
  const y = store.now.getFullYear();
  const total = store.state.habitConfigs.length;
  const done = store.state.habitConfigs.reduce((n, _, h) => n + (getValue(y, m, h, todayD) ? 1 : 0), 0);
  return { done, total, pct: total ? (done / total) * 100 : 0 };
}

export function weekStats() {
  const y = store.now.getFullYear();
  const m = store.now.getMonth();
  const day = store.now.getDate();
  const start = new Date(y, m, day);
  start.setDate(day - start.getDay() + 1);
  let done = 0;
  let total = 0;
  for (let i = 0; i < 7; i++) {
    const x = new Date(start);
    x.setDate(start.getDate() + i);
    const xy = x.getFullYear();
    const xm = x.getMonth();
    const xd = x.getDate();
    total += store.state.habitConfigs.length;
    store.state.habitConfigs.forEach((_, h) => {
      if (getValue(xy, xm, h, xd)) done++;
    });
  }
  return { done, total, pct: total ? (done / total) * 100 : 0 };
}

export function bestStreak() {
  const s = selectedStats();
  let run = 0;
  let best = 0;
  s.daily.forEach(v => {
    if (v > 0) {
      run++;
      best = Math.max(best, run);
    } else {
      run = 0;
    }
  });
  return best;
}

const GAMING_HINTS = [
  "minecraft", "sklauncher", "valorant", "cyberpunk", "wukong", "red dead",
  "sekiro", "genshin", "elden ring", "gta", "fortnite", "cs2", "dota", "league",
  "steam", "roblox", "hollow knight", "hades", "balatro", "terraria"
];
const FOCUS_HINTS = [
  "antigravity", "code", "vscode", "visual studio", "pycharm", "intellij",
  "blender", "premiere", "after effects", "photoshop", "illustrator", "figma",
  "python", "terminal", "powershell", "obsidian", "notion", "android studio",
  "xcode", "unity", "unreal", "godots", "github desktop", "habitly pro"
];

export function inferAppCategory(appName, explicitMap = {}) {
  if (explicitMap && explicitMap[appName]) return explicitMap[appName];
  const low = String(appName || "").toLowerCase();
  if (GAMING_HINTS.some(h => low.includes(h))) return "gaming";
  if (FOCUS_HINTS.some(h => low.includes(h))) return "focus";
  return "other";
}

export function habitDescriptiveStats(habitIndex) {
  const y = store.selectedYear;
  const m = store.selectedMonth;
  const days = daysInMonth(y, m);
  let doneDays = 0;
  let longest = 0;
  let run = 0;
  let wkDone = 0;
  let wkTotal = 0;
  let weDone = 0;
  let weTotal = 0;
  const completedList = [];
  const pattern = [];

  for (let d = 1; d <= days; d++) {
    const dt = new Date(y, m, d);
    const isWe = dt.getDay() === 0 || dt.getDay() === 6;
    const isDone = getValue(y, m, habitIndex, d);
    pattern.push({ day: d, done: isDone, weekend: isWe });
    if (isWe) weTotal++;
    else wkTotal++;
    if (isDone) {
      doneDays++;
      run++;
      longest = Math.max(longest, run);
      completedList.push(d);
      if (isWe) weDone++;
      else wkDone++;
    } else {
      run = 0;
    }
  }

  let currentStreak = 0;
  const isCurMonth = y === store.now.getFullYear() && m === store.now.getMonth();
  const limitDay = isCurMonth ? store.now.getDate() : days;
  for (let d = limitDay; d >= 1; d--) {
    if (getValue(y, m, habitIndex, d)) currentStreak++;
    else if (d < limitDay) break;
  }

  const lastDoneDay = completedList.length ? completedList[completedList.length - 1] : null;
  return {
    days,
    doneDays,
    missedDays: Math.max(0, days - doneDays),
    ratePct: days ? Math.round((doneDays / days) * 100) : 0,
    currentStreak,
    bestStreak: longest,
    weekdayRate: wkTotal ? Math.round((wkDone / wkTotal) * 100) : 0,
    weekendRate: weTotal ? Math.round((weDone / weTotal) * 100) : 0,
    lastDoneDay,
    pattern
  };
}
