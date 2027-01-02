// Elevation profile with the gradient strip (SVG). Linked to the map: moving
// over the profile calls onHover(distance or null); the returned function
// moves the profile's cursor from the map. A readout at the cursor shows the
// distance, the elevation, and the bin's gradient (values of the analysis;
// the elevation between a bin's ends is drawn as the straight line it is).
// { compact: true } draws a low version without the legend, for the header.
// { onSelect(from, to) }: dragging across the profile (mouse, pen, or a
// sideways swipe) chooses a stretch (Phase 20.2); the returned function's
// showStretch(from, to) shades one, showStretch(null) clears it.
// showPace(along) colours the line by the pacing report's pace along the way
// (Phase 24.1, ADR-054); showPace(null) draws it plain again.

import { chartWidth, el, km, metres, svgEl, num } from "./dom.js";
import { t } from "./i18n.js";

export const BANDS = [
  ["< 5 %", 5, "--g0"], ["5–15 %", 15, "--g1"], ["15–25 %", 25, "--g2"],
  ["25–40 %", 40, "--g3"], ["40–60 %", 60, "--g4"], ["≥ 60 %", Infinity, "--g5"],
];
const bandColor = (g) => (g == null ? "var(--line)" : `var(${BANDS.find(([, hi]) => Math.abs(g) < hi)[2]})`);

export function renderProfile(box, legend, analysis, onHover, { compact = false, onSelect = null } = {}) {
  const bins = analysis.profile.filter((b) => b.ele_start_m != null && b.ele_end_m != null);
  if (!bins.length) {
    box.replaceChildren(compact ? "" : el("p", { class: "muted" }, t("No elevation: profile unknown.")));
    legend?.replaceChildren();
    return () => {};
  }
  const W = compact ? 1000 : chartWidth(), H = compact ? 120 : 260, L = 50, R = 10, T = compact ? 22 : 24;
  const strip = compact ? 6 : 14, B = (compact ? 22 : 34) + strip;
  const total = bins[bins.length - 1].end_distance_m;
  const eles = bins.flatMap((b) => [b.ele_start_m, b.ele_end_m]);
  let lo = Math.min(...eles), hi = Math.max(...eles);
  const pad = Math.max(10, (hi - lo) * 0.05); lo -= pad; hi += pad;
  const x = (d) => L + (d / total) * (W - L - R);
  const y = (e) => T + (1 - (e - lo) / (hi - lo)) * (H - T - B);
  const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", class: compact ? "profile compact" : "profile",
    "aria-label": t("Elevation profile, {distance}, {low} to {high}",
      { distance: km(total), low: metres(lo + pad), high: metres(hi - pad) }) });

  const points = [[x(0), y(bins[0].ele_start_m)], ...bins.map((b) => [x(b.end_distance_m), y(b.ele_end_m)])];
  const line = points.map(([px, py]) => `${px.toFixed(1)},${py.toFixed(1)}`).join(" ");
  const base = H - B;
  svg.append(svgEl("polygon", { points: `${x(0)},${base} ${line} ${x(total)},${base}`, fill: "var(--area)" }));
  const plain = svgEl("polyline", { points: line, fill: "none", stroke: "var(--accent)", "stroke-width": "2" });
  const paced = svgEl("g", {});
  svg.append(plain, paced);
  for (const b of analysis.profile) {
    const rect = svgEl("rect", { x: x(b.start_distance_m), y: base + 3, height: strip,
      width: Math.max(0.5, x(b.end_distance_m) - x(b.start_distance_m)), fill: bandColor(b.gradient_percent) });
    if (!compact) {
      const title = svgEl("title");
      title.textContent = `km ${num((b.start_distance_m / 1000), 2)}: `
        + (b.gradient_percent == null ? t("unknown") : num(b.gradient_percent, 0) + " %");
      rect.append(title);
    }
    svg.append(rect);
  }
  const ticks = compact ? 1 : 5;
  for (let i = 0; i <= ticks; i++) {
    const e = lo + pad + (i / ticks) * (hi - lo - 2 * pad);
    svg.append(svgEl("line", { x1: L, x2: W - R, y1: y(e), y2: y(e), stroke: "var(--line)", "stroke-width": "0.5" }));
    const label = svgEl("text", { x: L - 6, y: y(e) + 4, "text-anchor": "end" });
    label.textContent = Math.round(e) + " m"; svg.append(label);
  }
  // km labels at least 60 units apart (about 60 px: W follows the screen).
  const step = [500, 1000, 2000, 5000, 10000, 20000, 50000]
    .find((s) => (s / total) * (W - L - R) >= 60) || 100000;
  for (let d = 0; d <= total; d += step * (compact ? 2 : 1)) {
    const label = svgEl("text", { x: x(d), y: H - 5, "text-anchor": "middle" });
    label.textContent = num(d / 1000, 1, 0) + " km"; svg.append(label);
  }

  // Cursor and readout.
  const cursor = svgEl("line", { y1: T, y2: base, stroke: "var(--text)", "stroke-width": "1", visibility: "hidden" });
  const dot = svgEl("circle", { r: 4, fill: "var(--accent)", stroke: "var(--panel)", "stroke-width": "2", visibility: "hidden" });
  const readout = svgEl("text", { y: T - 8, class: "readout", visibility: "hidden" });
  svg.append(cursor, dot, readout);
  const binAt = (d) => bins.find((b) => d <= b.end_distance_m) || bins[bins.length - 1];
  const moveCursor = (d) => {
    const hidden = d == null;
    for (const node of [cursor, dot, readout]) node.setAttribute("visibility", hidden ? "hidden" : "visible");
    if (hidden) return;
    const b = binAt(d);
    const f = b.end_distance_m > b.start_distance_m
      ? Math.min(1, Math.max(0, (d - b.start_distance_m) / (b.end_distance_m - b.start_distance_m))) : 0;
    const e = b.ele_start_m + f * (b.ele_end_m - b.ele_start_m);
    cursor.setAttribute("x1", x(d)); cursor.setAttribute("x2", x(d));
    dot.setAttribute("cx", x(d)); dot.setAttribute("cy", y(e));
    readout.textContent = `km ${num(d / 1000, 2)} · ${Math.round(e)} m · `
      + (b.gradient_percent == null ? t("unknown") : `${num(b.gradient_percent, 0)} %`);
    const right = x(d) > W * 0.75;
    readout.setAttribute("x", x(d) + (right ? -8 : 8));
    readout.setAttribute("text-anchor", right ? "end" : "start");
  };
  const distanceAt = (e) => {
    const r = svg.getBoundingClientRect();
    return Math.min(total, Math.max(0, ((((e.clientX - r.left) / r.width) * W - L) / (W - L - R)) * total));
  };
  svg.addEventListener("mousemove", (e) => {
    const d = distanceAt(e);
    moveCursor(d);
    onHover(d);
  });
  svg.addEventListener("mouseleave", () => { moveCursor(null); onHover(null); });
  if (onSelect) addSelection(svg, cursor, distanceAt, x, T, base, total, onSelect, moveCursor);
  if (!compact) moveCursor.showPace = (along) => showPace(plain, paced, bins, points, along, legend);
  box.replaceChildren(svg);
  legend?.replaceChildren(el("span", {}, t("Gradient per 50 m (absolute):")), ...BANDS.map(([label, , color]) =>
    el("span", {}, el("span", { class: "swatch", style: `background: var(${color})` }), label)));
  return moveCursor;
}

// Pace along the way: one polyline per run of bins with the same pace,
// thicker where it is not usual (colour is not the only cue). Only for the
// default window, whose usual range was measured; the twin is the list on
// the Overview tab.
export const PACES = [
  ["slower", "slower than usual", "--pace-slower"],
  ["usual", "usual", "--pace-usual"],
  ["faster", "faster than usual", "--pace-faster"],
];
function showPace(plain, paced, bins, points, along, legend) {
  paced.replaceChildren();
  legend?.querySelector(".pace-legend")?.remove();
  const usable = along && along.chance_range && along.bins.length === bins.length;
  plain.setAttribute("visibility", usable ? "hidden" : "visible");
  if (!usable) return;
  let start = 0;
  for (let i = 1; i <= bins.length; i++) {
    const pace = along.bins[start].pace ?? "usual";
    if (i < bins.length && (along.bins[i].pace ?? "usual") === pace) continue;
    const run = points.slice(start, i + 1).map(([px, py]) => `${px.toFixed(1)},${py.toFixed(1)}`).join(" ");
    paced.append(svgEl("polyline", { points: run, fill: "none", stroke: `var(--pace-${pace})`,
      "stroke-width": pace === "usual" ? "2" : "4", "stroke-linecap": "round" }));
    start = i;
  }
  legend?.append(el("span", { class: "pace-legend" },
    el("span", {}, t("Line: pace for the terrain, against this hike's own average:")),
    ...PACES.map(([, label, colour]) =>
      el("span", {}, el("span", { class: "swatch", style: `background: var(${colour})` }), t(label)))));
}

// A stretch chosen by dragging; a drag shorter than 1/200 of the way is a
// click and keeps the stretch shown before.
function addSelection(svg, cursor, distanceAt, x, top, base, total, onSelect, moveCursor) {
  svg.classList.add("selectable");
  const band = svgEl("rect", { y: top, height: base - top, class: "stretch-band", visibility: "hidden" });
  svg.insertBefore(band, cursor);
  let shown = null, anchor = null;
  const draw = (range) => {
    band.setAttribute("visibility", range ? "visible" : "hidden");
    if (!range) return;
    const [a, b] = range;
    band.setAttribute("x", x(Math.min(a, b)));
    band.setAttribute("width", Math.max(1, Math.abs(x(b) - x(a))));
  };
  svg.addEventListener("pointerdown", (e) => {
    if (e.button !== 0) return;
    anchor = distanceAt(e);
    svg.setPointerCapture(e.pointerId);
  });
  svg.addEventListener("pointermove", (e) => { if (anchor != null) draw([anchor, distanceAt(e)]); });
  svg.addEventListener("pointerup", (e) => {
    if (anchor == null) return;
    const a = Math.min(anchor, distanceAt(e)), b = Math.max(anchor, distanceAt(e));
    anchor = null;
    if (b - a < total / 200) { draw(shown); return; }
    shown = [a, b]; draw(shown); onSelect(a, b);
  });
  svg.addEventListener("pointercancel", () => { anchor = null; draw(shown); });
  moveCursor.showStretch = (a, b) => { shown = a == null ? null : [a, b]; draw(shown); };
}
