// Conditions and equipment the user notes for an activity (Phase 12.1): toggle
// chips from fixed lists (alpha.domain.track). Every click saves the whole
// list of its category; nothing is typed, so nothing free-form is stored.

import { el, num } from "./dom.js";
import { t } from "./i18n.js";

export const CONDITIONS = [
  ["dry", "dry"], ["wet", "wet"], ["mud", "mud"], ["snow", "snow"],
  ["ice", "ice"], ["hot", "hot"], ["cold", "cold"], ["windy", "windy"],
];
export const EQUIPMENT = [
  ["poles", "poles"], ["heavy_boots", "heavy boots"], ["trail_shoes", "trail shoes"],
  ["traction", "microspikes / crampons"], ["winter_gear", "winter gear"],
];

export const SEASONS = [["winter", "winter"], ["spring", "spring"], ["summer", "summer"], ["autumn", "autumn"]];
export const seasonColour = (s) => `var(--season-${s || "none"}, var(--e-none))`;

export const seasonLabel = (value) => t((SEASONS.find(([v]) => v === value) || [, value])[1]);
// "snow_or_ice": snow and ice as one note in the context-factor fit (Phase 15.7).
const FIT_ONLY = [["snow_or_ice", "snow or ice"]];
export const conditionLabel = (value) => t(([...CONDITIONS, ...FIT_ONLY].find(([v]) => v === value) || [, value])[1]);
export const equipmentLabel = (value) => t((EQUIPMENT.find(([v]) => v === value) || [, value])[1]);

// The weight the user carried (Phase 18.3): "8.5 kg carried".
export const carriedLabel = (kg) => t("{kg} kg carried", { kg: num(kg, 1, 0) });
const MAX_CARRIED_KG = 100; // as alpha.domain.track.MAX_CARRIED_KG

// The season and the user's notes as one short text ("" when there is none).
export function contextText(record) {
  return [
    record.season ? seasonLabel(record.season) : null,
    ...(record.conditions || []).map(conditionLabel),
    ...(record.equipment || []).map(equipmentLabel),
    record.carried_kg != null ? carriedLabel(record.carried_kg) : null,
  ].filter(Boolean).join(" · ");
}

// The number of notes an activity has (for folded note rows).
export const noteCount = (record) => (record.conditions || []).length + (record.equipment || []).length
  + (record.carried_kg != null ? 1 : 0);

// save(body) -> Promise: sends { conditions: [...] } or { equipment: [...] }.
// status: a text to show at first (e.g. "saved" after the page was redrawn).
export function contextPicker(record, save, { compact = false, status = "" } = {}) {
  const note = el("span", { class: "muted chip-status", role: "status" }, status);
  const row = (title, field, options, chosen) => {
    const selected = new Set(chosen);
    const chips = options.map(([value, label]) => {
      const chip = el("button", { type: "button", class: "chip", "aria-pressed": String(selected.has(value)) }, t(label));
      chip.addEventListener("click", async () => {
        if (selected.has(value)) selected.delete(value); else selected.add(value);
        chip.setAttribute("aria-pressed", String(selected.has(value)));
        const ordered = options.map(([v]) => v).filter((v) => selected.has(v));
        for (const c of chips) c.disabled = true;
        note.textContent = t("Saving…");
        try {
          await save({ [field]: ordered });
          note.textContent = "✓ " + t("saved");
        } catch (e) {
          note.textContent = String(e.message || e);
        } finally { for (const c of chips) c.disabled = false; }
      });
      return chip;
    });
    return el("div", { class: "chip-row" }, el("span", { class: "chip-title" }, title), ...chips);
  };
  // Carried weight: a number in kg, saved when it changes; empty clears it.
  // A text field, not type=number: a number field reads "8,5" as empty in
  // an English browser, which would clear the note (18.5 review). Both a
  // decimal point and a decimal comma are accepted.
  const weight = el("input", { type: "text", inputmode: "decimal", class: "kg-input",
    "aria-label": t("Carried weight in kg") });
  if (record.carried_kg != null) weight.value = num(record.carried_kg, 1, 0);
  weight.addEventListener("change", async () => {
    const text = weight.value.trim();
    const kg = /^\d+([.,]\d+)?$/.test(text) ? Number(text.replace(",", ".")) : NaN;
    if (text && (!Number.isFinite(kg) || kg < 0 || kg > MAX_CARRIED_KG)) {
      note.textContent = t("Not saved: the carried weight must be a number from 0 to {max} kg.",
        { max: MAX_CARRIED_KG });
      return;
    }
    weight.disabled = true;
    note.textContent = t("Saving…");
    try {
      await save(text ? { carried_kg: kg } : { clear_carried_kg: true });
      note.textContent = "✓ " + t("saved");
    } catch (e) {
      note.textContent = String(e.message || e);
    } finally { weight.disabled = false; }
  });
  const load = el("div", { class: "chip-row" }, el("span", { class: "chip-title" }, t("Carried")),
    el("label", { class: "kg" }, weight, " kg"),
    el("span", { class: "muted" }, t("your own value; empty: not noted")));
  return el("div", { class: "context" + (compact ? " compact" : "") },
    row(t("Conditions"), "conditions", CONDITIONS, record.conditions || []),
    row(t("Equipment"), "equipment", EQUIPMENT, record.equipment || []), load, note);
}
