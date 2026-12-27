// A stretch of the profile (Phase 20.2, ADR-048): chosen by dragging across
// the profile or typed in km. The server widens it to whole 50 m bins and
// calculates everything; the page only draws the report.

import { api, state } from "./api.js";
import { el, hm, km, metres, num, showError, table } from "./dom.js";
import { t } from "./i18n.js";
import { issueLabel, noteText } from "./notes.js";
import { saveStretchForm } from "./stretches.js";

// onShown(from, to) gets the widened stretch (null when cleared), to shade
// it on the profile and the map.
export function stretchBlock(id, totalM, onShown) {
  const field = (label) => el("input", { type: "text", inputmode: "decimal", "aria-label": label });
  const from = field(t("From (km)")), to = field(t("To (km)"));
  const show = el("button", { type: "submit" }, t("Show stretch"));
  const clear = el("button", { type: "button", class: "secondary" }, t("Clear"));
  const result = el("div", {});
  const form = el("form", { class: "row stretch-form" },
    el("label", {}, t("From (km)") + " ", from), el("label", {}, t("To (km)") + " ", to), show, clear);
  const hint = el("p", { class: "muted" }, t("Drag across the profile, or type a stretch in km."));
  const box = el("div", {}, el("h3", {}, t("A stretch of the way")), hint, form, result);

  const readKm = (input) => Number(input.value.trim().replace(",", "."));
  const select = (a, b) => {
    from.value = num(a / 1000, 2, 2); to.value = num(b / 1000, 2, 2);
    load(a, b);
  };
  // note: a line above the report, e.g. that the range was shortened.
  const load = (a, b, note = null) => {
    result.replaceChildren(el("p", { class: "muted" }, t("Loading…")));
    const q = new URLSearchParams({ elevation: state.elevation, from_m: String(a), to_m: String(b) });
    api(`/tracks/${id}/stretch?${q}`).then((r) => {
      from.value = num(r.start_distance_m / 1000, 2, 2); to.value = num(r.end_distance_m / 1000, 2, 2);
      result.replaceChildren(...(note ? [el("p", { class: "muted" }, note)] : []), report(r),
        saveStretchForm(id, { from_m: r.start_distance_m, to_m: r.end_distance_m }));
      onShown(r.start_distance_m, r.end_distance_m);
    }).catch((e) => showError(result, e));
  };
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const a = readKm(from) * 1000, b = readKm(to) * 1000;
    if (!Number.isFinite(a) || !Number.isFinite(b) || from.value.trim() === "" || to.value.trim() === "") {
      showError(result, t("Type both ends in km, for example 1.5 and 3."));
      return;
    }
    // Past the end: shortened to the track's end, and said so.
    load(a, Math.min(b, totalM), b > totalM ? t("Shortened to the end of the track ({km}).", { km: km(totalM) }) : null);
  });
  clear.addEventListener("click", () => {
    from.value = ""; to.value = ""; result.replaceChildren(); onShown(null, null);
  });
  return { box, select };
}

const pct = (v) => (v == null ? "–" : num(v, 1) + " %");
const rate = (v) => (v == null ? "–" : num(Math.round(v), 0) + " m/h");

function report(r) {
  const row = (label, value) => el("tr", {}, el("th", { scope: "row" }, label), el("td", { class: "num" }, value));
  const rows = [
    row(t("Distance"), km(r.distance_m)),
    row(t("Ascent / descent"), r.ascent_m == null ? t("unknown") : `${metres(r.ascent_m)} / ${metres(r.descent_m)}`),
    row(t("Elevation from – to"), r.ele_start_m == null ? t("unknown") : `${metres(r.ele_start_m)} – ${metres(r.ele_end_m)}`),
    row(t("Lowest / highest"), r.min_elevation_m == null ? t("unknown") : `${metres(r.min_elevation_m)} / ${metres(r.max_elevation_m)}`),
    row(t("Average gradient"), pct(r.average_gradient_percent)),
    row(t("Steepest 50 m up / down"), `${pct(r.steepest_up_percent)} / ${pct(r.steepest_down_percent)}`),
  ];
  if (r.moving_s != null) {
    rows.push(
      row(t("Moving"), hm(r.moving_s)),
      row(t("Not moving"), hm(r.not_moving_s)),
      row(t("Speed"), r.speed_m_s == null ? "–" : num(r.speed_m_s * 3.6, 1) + " km/h"),
      row(t("Up / down per moving hour"), `${rate(r.ascent_m_h)} / ${rate(r.descent_m_h)}`));
  }
  const tag = el("span", { class: "tag" }, t("calculated"));
  return el("div", {},
    el("p", {}, `${num(r.start_distance_m / 1000, 2)}–${num(r.end_distance_m / 1000, 2)} km `, tag),
    el("div", { class: "scroll" }, table([[t("Value")], [t("This stretch"), true]], rows)),
    ...r.warnings.map((w) => el("p", { class: "muted" },
      t("{issue} in this stretch: {n}", { issue: issueLabel(w.code), n: String(w.count) }))),
    el("ul", { class: "notes" }, ...r.notes.map((n) => el("li", {}, noteText(n)))));
}

