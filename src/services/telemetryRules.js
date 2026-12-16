import { getValue, isDayLocked, setValue, store } from "../state/store.js";

export const RULE_LABELS = {
  focus_min: mins => `Focus ≥ ${mins}m`,
  gaming_max: mins => `Gaming ≤ ${mins}m`
};

export function formatRuleBadge(rule) {
  if (!rule || !RULE_LABELS[rule.type]) return "";
  return RULE_LABELS[rule.type](rule.minutes);
}

/**
 * Evaluate a single habit rule against a day's telemetry payload.
 * Returns boolean if deterministic, or null if no rule / no telemetry yet.
 */
export function evaluateRule(rule, telemetry) {
  if (!rule || !telemetry) return null;
  const focusMins = Number(telemetry.focusMinutes || 0);
  const gamingMins = Number(telemetry.gamingMinutes || 0);

  if (rule.type === "focus_min") {
    return focusMins >= rule.minutes;
  }
  if (rule.type === "gaming_max") {
    return gamingMins <= rule.minutes;
  }
  return null;
}

/**
 * Apply configured telemetry rules for today's date when Smart-RPC sync is enabled
 * and today's telemetry document exists. Returns count of habits updated.
 */
export function applyTodayTelemetryRules(telemetry) {
  if (!telemetry || !store.state.settings?.rpcSyncEnabled) return 0;

  const y = store.now.getFullYear();
  const m = store.now.getMonth();
  const d = store.now.getDate();
  if (isDayLocked(y, m, d)) return 0;
  let changed = 0;

  store.state.habitConfigs.forEach((habit, idx) => {
    if (!habit.rule) return;
    const expected = evaluateRule(habit.rule, telemetry);
    if (expected === null) return;
    const current = getValue(y, m, idx, d);
    if (current !== expected) {
      setValue(y, m, idx, d, expected);
      changed++;
    }
  });

  return changed;
}
