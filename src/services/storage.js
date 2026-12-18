import {
  collection,
  doc,
  getDoc,
  getDocs,
  onSnapshot,
  serverTimestamp,
  setDoc
} from "https://www.gstatic.com/firebasejs/12.8.0/firebase-firestore.js";
import { db } from "../config/firebase.js";
import { autoLockExpiredDays, normalizeState, store, todayDateKey } from "../state/store.js";
import { applyTodayTelemetryRules } from "./telemetryRules.js";

let unsubTodayTelemetry = null;
let unsubHistoryTelemetry = null;
let watchedHistoryDate = null;
let unsubUserSettings = null;
let isSaving = false;

export function userDoc() {
  return store.currentUser ? doc(db, "users", store.currentUser.uid) : null;
}

function normalizeTelemetryDoc(snap) {
  if (!snap || !snap.exists()) return null;
  const raw = snap.data() || {};
  return {
    gamingMinutes: Number(raw.gamingMinutes || 0),
    focusMinutes: Number(raw.focusMinutes || 0),
    otherMinutes: Number(raw.otherMinutes || 0),
    apps: raw.apps && typeof raw.apps === "object" ? raw.apps : {},
    appCategories: raw.appCategories && typeof raw.appCategories === "object" ? raw.appCategories : {},
    logs: Array.isArray(raw.logs) ? raw.logs : [],
    source: raw.source || "smart-rpc",
    status: String(raw.status || ""),
    updatedAt: raw.updatedAt || null
  };
}

export async function loadUserFromCloud(user) {
  const ref = doc(db, "users", user.uid);
  const snap = await getDoc(ref);
  if (snap.exists()) {
    const cloud = snap.data();
    store.state = normalizeState(cloud);
  } else {
    // First-time user: the cloud document is the single source of truth.
    store.state = normalizeState(null);
    await setDoc(ref, {
      profile: {
        uid: user.uid,
        displayName: user.displayName || "Habitly user",
        email: user.email || "",
        photoURL: user.photoURL || "",
        createdAt: serverTimestamp()
      },
      habits: store.state.habits,
      habitConfigs: store.state.habitConfigs,
      data: store.state.data,
      lockedDays: store.state.lockedDays || {},
      settings: store.state.settings,
      lastSaved: store.state.lastSaved,
      updatedAt: serverTimestamp()
    });
  }

  // Authoritative cloud-side immutable dayLocks merge
  try {
    const locksSnap = await getDocs(collection(db, "users", user.uid, "dayLocks"));
    if (!store.state.lockedDays) store.state.lockedDays = {};
    locksSnap.forEach(dSnap => {
      const ld = dSnap.data();
      if (ld && /^\d{4}-\d{2}-\d{2}$/.test(dSnap.id)) {
        store.state.lockedDays[dSnap.id] = {
          date: dSnap.id,
          lockedAt: String(ld.lockedAt || ""),
          done: Math.max(0, Number(ld.done || 0)),
          total: Math.max(0, Number(ld.total || 0)),
          remaining: Math.max(0, Number(ld.remaining || 0)),
          habitsDone: Array.isArray(ld.habitsDone) ? ld.habitsDone : [],
          autoLocked: Boolean(ld.autoLocked)
        };
      }
    });
  } catch (err) {
    console.warn("Could not read dayLocks subcollection:", err);
  }

  store.cloudReady = true;
  const expiredLocks = autoLockExpiredDays();
  if (expiredLocks.length) {
    await Promise.all(expiredLocks.map(rec => createCloudDayLock(rec)));
  }
}

export async function createCloudDayLock(lockRecord) {
  if (!store.currentUser || !lockRecord?.date) return false;
  try {
    const lockRef = doc(db, "users", store.currentUser.uid, "dayLocks", lockRecord.date);
    const existing = await getDoc(lockRef);
    if (!existing.exists()) {
      await setDoc(lockRef, {
        date: lockRecord.date,
        lockedAt: String(lockRecord.lockedAt || new Date().toISOString()),
        done: Math.max(0, Number(lockRecord.done || 0)),
        total: Math.max(0, Number(lockRecord.total || 0)),
        remaining: Math.max(0, Number(lockRecord.remaining || 0)),
        habitsDone: Array.isArray(lockRecord.habitsDone) ? lockRecord.habitsDone : [],
        autoLocked: Boolean(lockRecord.autoLocked)
      });
    }
    return true;
  } catch (error) {
    console.warn("Day lock write warning:", error);
    return false;
  }
}

export async function saveUserToCloud() {
  if (!store.currentUser || !store.cloudReady || !store.dirty || isSaving) return;
  isSaving = true;
  store.state.lastSaved = new Date().toISOString();
  const saveEl = document.getElementById("saveStatus");
  const sideEl = document.getElementById("sideSave");
  if (saveEl) saveEl.textContent = "● Syncing to cloud";
  if (sideEl) sideEl.textContent = "Syncing to cloud…";

  try {
    await setDoc(
      userDoc(),
      {
        profile: {
          uid: store.currentUser.uid,
          displayName: store.currentUser.displayName || "Habitly user",
          email: store.currentUser.email || "",
          photoURL: store.currentUser.photoURL || ""
        },
        habits: store.state.habits,
        habitConfigs: store.state.habitConfigs,
        data: store.state.data,
        lockedDays: store.state.lockedDays || {},
        settings: store.state.settings,
        lastSaved: store.state.lastSaved,
        updatedAt: serverTimestamp()
      },
      { merge: true }
    );
    store.dirty = false;
    if (saveEl) saveEl.textContent = "● All changes synced";
    if (sideEl) sideEl.textContent = "Cloud synced";
  } catch (error) {
    console.error("Cloud sync failed:", error);
    if (saveEl) saveEl.textContent = "● Cloud sync failed";
    if (sideEl) sideEl.textContent = "Cloud sync failed";
    // The app intentionally does not fall back to local-only storage.
  } finally {
    isSaving = false;
  }
}

export function saveNow() {
  return saveUserToCloud();
}

export async function saveRpcSyncSetting(enabled) {
  store.state.settings = {
    ...(store.state.settings || {}),
    rpcSyncEnabled: Boolean(enabled)
  };
  if (!store.currentUser || !store.cloudReady) return;
  try {
    await setDoc(
      userDoc(),
      {
        settings: { rpcSyncEnabled: Boolean(enabled) },
        updatedAt: serverTimestamp()
      },
      { merge: true }
    );
  } catch (error) {
    console.error("Failed to update rpcSyncEnabled:", error);
    store.dirty = true;
  }
}

export function attachCloudListeners(user, { onTelemetryUpdate, onSettingsSync }) {
  detachCloudListeners();
  if (!user) return;

  const todayKey = todayDateKey();
  const todayRef = doc(db, "users", user.uid, "telemetry", todayKey);
  unsubTodayTelemetry = onSnapshot(
    todayRef,
    snap => {
      const telemetry = normalizeTelemetryDoc(snap);
      store.todayTelemetry = telemetry;
      if (telemetry) {
        store.telemetryByDate[todayKey] = telemetry;
        applyTodayTelemetryRules(telemetry);
      } else {
        delete store.telemetryByDate[todayKey];
      }
      if (onTelemetryUpdate) onTelemetryUpdate(telemetry);
    },
    error => {
      console.warn("Today telemetry snapshot warning:", error);
    }
  );

  const userRef = doc(db, "users", user.uid);
  unsubUserSettings = onSnapshot(
    userRef,
    snap => {
      if (!snap.exists()) return;
      const remoteSync = snap.data()?.settings?.rpcSyncEnabled;
      if (typeof remoteSync === "boolean" && remoteSync !== store.state.settings?.rpcSyncEnabled) {
        store.state.settings.rpcSyncEnabled = remoteSync;
        if (remoteSync && store.todayTelemetry) {
          applyTodayTelemetryRules(store.todayTelemetry);
        }
        if (onSettingsSync) onSettingsSync(remoteSync);
      }
    },
    error => {
      console.warn("User settings snapshot warning:", error);
    }
  );
}

export async function loadTelemetryDateRange(dateKeys) {
  if (!store.currentUser || !store.cloudReady || !Array.isArray(dateKeys)) return;
  await Promise.all(
    dateKeys.map(async dKey => {
      if (store.telemetryByDate[dKey]) return;
      try {
        const snap = await getDoc(doc(db, "users", store.currentUser.uid, "telemetry", dKey));
        const tel = normalizeTelemetryDoc(snap);
        if (tel) store.telemetryByDate[dKey] = tel;
      } catch {
        // Ignore missing/unreachable date docs cleanly.
      }
    })
  );
}

export function watchHistoryDayTelemetry(dateStr, onUpdate) {
  if (!store.currentUser || !store.cloudReady) return;
  const todayKey = todayDateKey();
  if (dateStr === todayKey) {
    if (unsubHistoryTelemetry) {
      unsubHistoryTelemetry();
      unsubHistoryTelemetry = null;
      watchedHistoryDate = null;
    }
    return;
  }
  if (watchedHistoryDate === dateStr && unsubHistoryTelemetry) return;

  if (unsubHistoryTelemetry) {
    unsubHistoryTelemetry();
    unsubHistoryTelemetry = null;
  }
  watchedHistoryDate = dateStr;
  const ref = doc(db, "users", store.currentUser.uid, "telemetry", dateStr);
  unsubHistoryTelemetry = onSnapshot(
    ref,
    snap => {
      const telemetry = normalizeTelemetryDoc(snap);
      if (telemetry) {
        store.telemetryByDate[dateStr] = telemetry;
      } else {
        delete store.telemetryByDate[dateStr];
      }
      if (onUpdate) onUpdate(dateStr, telemetry);
    },
    error => {
      console.warn("History telemetry snapshot warning:", error);
    }
  );
}

export function detachCloudListeners() {
  if (unsubTodayTelemetry) {
    unsubTodayTelemetry();
    unsubTodayTelemetry = null;
  }
  if (unsubHistoryTelemetry) {
    unsubHistoryTelemetry();
    unsubHistoryTelemetry = null;
  }
  if (unsubUserSettings) {
    unsubUserSettings();
    unsubUserSettings = null;
  }
  watchedHistoryDate = null;
  store.todayTelemetry = null;
  store.telemetryByDate = {};
}
