// The personal speeds view.

import { api, state } from "./api.js";
import { conditionLabel, equipmentLabel } from "./context.js";
import { el, num, routes, showError, svgEl, table } from "./dom.js";
import { explainBlock } from "./explain.js";
import { t } from "./i18n.js";
import { factorLine, routeGates } from "./infographics.js";
import { helpPanel } from "./check.js";
import { serverText } from "./notes.js";
import { METHODS } from "./scenarios.js";

export function renderSpeeds(view) {
  const pictures = el("div", {}, el("p", { class: "muted" }, t("Loading…")));
  view.replaceChildren(el("div", { class: "page" },
    el("section", { class: "card" },
      el("h2", {}, t("Personal speeds") + " ", el("span", { class: "tag" }, t("fitted"))),
      el("p", { class: "muted" }, t("Fitted from your activities with normal effort or no effort set: how much faster or slower than the "
        + "DIN 33466 standard hiker you walk, and how well that predicts a route left out. Set the effort of an "
        + "activity in its details.")),
      pictures,
      el("h3", {}, t("In words")),
      explainBlock("/baseline/explanation", new URLSearchParams({ elevation: state.elevation }),
        t("Explain again"), { autoload: true }))));
  Promise.all([api(`/baseline?${new URLSearchParams({ elevation: state.elevation })}`),
    api("/data-check").catch(() => null)]).then(([report, check]) => {
    const line = factorLine(report);
    pictures.replaceChildren(...[
      ...helpPanel(report, check),
      el("h3", {}, t("Your speed factor") + " ", el("span", { class: "tag" }, t("fitted"))),
      line || el("p", { class: "muted" }, t("No fitted activities yet.")),
      el("h3", {}, t("Routes the models need")),
      routeGates(report),
      ...durationMethods(report.duration_methods),
      ...contextFactors(report.context_factors),
    ]);
  }).catch((e) => showError(pictures, e));
}

// The published duration methods on the fitted activities (Phase 19.3):
// each method as published against the recorded times, and with a personal
// factor validated by leaving one route out. Below the minimum of routes no
// method is validated, and none is named as the lowest.
function percent(v) {
  return (v > 0 ? "+" : "") + num(v * 100, 0) + " %";
}

function durationMethods(c) {
  if (!c || !c.methods.length) return [];
  const rows = c.methods.map((m) => {
    const label = t(METHODS[m.method]?.label || m.label);
    const f = m.with_factor;
    return el("tr", {},
      el("td", {}, c.lowest.includes(m.method) ? el("strong", {}, label) : label),
      el("td", { class: "num" }, percent(m.published.median_error)),
      el("td", { class: "num" }, f ? "×" + num(f.speed_multiplier, 2) : "–"),
      el("td", { class: "num" }, f ? num(f.validation.median_abs_error * 100, 0) + " %" : "–"));
  });
  const parts = [
    el("h3", {}, t("Published methods on your hikes") + " ", el("span", { class: "tag" }, t("observed")), " ",
      el("span", { class: "tag" }, t("fitted"))),
    el("p", { class: "muted" }, t("{n} activities on {routes}.", { n: c.n_activities, routes: routes(c.n_routes) })),
    el("div", { class: "scroll" }, table(
      [[t("Method")], [t("As published"), true], [t("Your factor"), true], [t("Error, route left out"), true]], rows)),
    el("p", { class: "muted" }, serverText(c.note)),
    el("p", { class: "muted" }, t("As published: the method's median moving time against yours (+ means the method "
      + "gives more time). Your factor: your speed on that method, fitted like the DIN factor.")),
  ];
  if (c.lowest.length) {
    parts.push(el("p", { class: "muted" }, c.lowest.length > 1
      ? t("Lowest error on these hikes, in bold ({n} methods: differences of up to {tie} % count as equal).",
        { n: c.lowest.length, tie: num(c.tie_error * 100, 0) })
      : t("Lowest error on these hikes, in bold.")));
  } else {
    parts.push(el("p", { class: "muted" }, t("Not validated yet: {n} of {min} distinct routes. No method is named as the lowest.",
      { n: c.n_routes, min: c.min_routes })));
  }
  if (c.left_out.length) {
    parts.push(el("p", { class: "muted" }, t("Not compared: {items}", {
      items: c.left_out.map((e) => `#${e.track_id} (${serverText(e.reason)})`).join("; ") })));
  }
  return parts;
}

// Context factors (Phase 12.4, ADR-030): pace with / without each note, with
// its 95 % interval; notes below the gates say what they still need.
function noteLabel(note) {
  const [kind, value] = note.split(":");
  return kind === "condition" ? conditionLabel(value) : equipmentLabel(value);
}

function contextFactors(c) {
  if (!c || !c.factors.length) return [];
  const fitted = c.factors.filter((f) => f.factor != null);
  const parts = [el("h3", {}, t("Your notes and your pace") + " ", el("span", { class: "tag" }, t("fitted")))];
  if (fitted.length) {
    const W = 1000, row = 34, L = 190, R = 70, H = row * fitted.length + 30;
    const values = fitted.flatMap((f) => f.interval_95 || [f.factor]);
    const lo = Math.min(0.7, ...values) - 0.02, hi = Math.max(1.3, ...values) + 0.02;
    const x = (v) => L + ((v - lo) / (hi - lo)) * (W - L - R);
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": t("Pace with each note") });
    svg.append(svgEl("line", { x1: x(1), x2: x(1), y1: 4, y2: H - 22, stroke: "var(--muted)", "stroke-dasharray": "3 4" }));
    for (const [v, text] of [[lo + 0.02, t("slower")], [1, "x1.00"], [hi - 0.02, t("faster")]]) {
      const label = svgEl("text", { x: x(v), y: H - 6, "text-anchor": "middle" }); label.textContent = text; svg.append(label);
    }
    fitted.forEach((f, i) => {
      const y = 18 + i * row;
      const name = svgEl("text", { x: L - 10, y: y + 4, "text-anchor": "end" }); name.textContent = noteLabel(f.note); svg.append(name);
      if (f.interval_95) {
        svg.append(svgEl("line", { x1: x(f.interval_95[0]), x2: x(f.interval_95[1]), y1: y, y2: y,
          stroke: "var(--accent)", "stroke-width": "6", "stroke-linecap": "round", opacity: "0.35" }));
      }
      const dot = svgEl("circle", { cx: x(f.factor), cy: y, r: 6, fill: "var(--accent)" });
      const title = svgEl("title");
      title.textContent = t("{note}: x{f} ({lo}–{hi}, 95 %); {n} of the fitted activities, on {routes}", {
        note: noteLabel(f.note), f: num(f.factor, 2), lo: num(f.interval_95[0], 2), hi: num(f.interval_95[1], 2),
        n: f.n_with, routes: routes(f.n_with_routes) });
      dot.append(title); svg.append(dot);
      const value = svgEl("text", { x: W - R + 8, y: y + 4 }); value.textContent = "x" + num(f.factor, 2); svg.append(value);
    });
    parts.push(svg);
  }
  // Notes without a factor yet: "What would help" says what they need.
  if (c.validation) {
    parts.push(el("p", { class: "muted" }, t("Route left out: median error {a} % with the notes, {b} % without.", {
      a: num(c.validation.median_abs_error * 100, 0), b: num(c.validation.median_abs_error_without_notes * 100, 0) })));
  }
  parts.push(el("p", { class: "muted" }, t("A factor below 1 means slower with that note. It describes what went "
    + "together in your activities, not a cause, and is not used in the duration scenarios.")));
  return parts;
}
