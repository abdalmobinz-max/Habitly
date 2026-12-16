import { escapeHTML, store } from "../state/store.js";

export function renderSettings() {
  const box = document.getElementById("habitEditor");
  if (box) {
    const canDelete = store.state.habitConfigs.length > 1;
    box.innerHTML = store.state.habitConfigs
      .map((habit, i) => {
        const ruleType = habit.rule?.type || "none";
        const ruleMins = habit.rule?.minutes || 60;
        return `
          <div class="habit-row" data-habit-row="${i}">
            <input class="habit-input" data-i="${i}" value="${escapeHTML(habit.name)}" aria-label="Habit name ${i + 1}">
            <div class="habit-rule-group">
              <select class="rule-select" data-rule-type="${i}" aria-label="Telemetry rule for ${escapeHTML(habit.name)}">
                <option value="none" ${ruleType === "none" ? "selected" : ""}>Manual</option>
                <option value="focus_min" ${ruleType === "focus_min" ? "selected" : ""}>Focus ≥ mins</option>
                <option value="gaming_max" ${ruleType === "gaming_max" ? "selected" : ""}>Gaming ≤ mins</option>
              </select>
              <input class="rule-mins" type="number" min="1" max="1440" data-rule-mins="${i}" value="${ruleMins}" ${ruleType === "none" ? "disabled" : ""} title="Threshold minutes">
            </div>
            <button class="icon-btn" type="button" data-delete-habit="${i}" ${canDelete ? "" : "disabled"} title="Remove habit">✕</button>
          </div>
        `;
      })
      .join("");
  }

  const syncToggle = document.getElementById("rpcSyncToggle");
  if (syncToggle) {
    syncToggle.checked = store.state.settings?.rpcSyncEnabled !== false;
  }

  const uidEl = document.getElementById("settingsUidValue");
  if (uidEl) {
    uidEl.textContent = store.currentUser?.uid || "Not signed in";
  }
}
