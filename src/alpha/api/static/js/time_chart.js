// Time against distance (Phase 24.2, ADR-054): distance across, moving time
// down, so a steeper line is a slower part. One chart for the walks over a
// named stretch, the walks of the same line, and a plan's estimate against
// the walk that followed it. The page only draws the reports' values; the
// twin of every chart is a table next to it (stretches.js, same_line.js,
// compare.js).
//
// timeChart({ series, band, label }):
//   series: [{ label, distances, values, style, end }], values in seconds or
//     null (a break in the line); end: a shorter label for the line's end;
//     style "main" (accent, labelled at its end),
//     "other" (thin, grey), "estimate" (dashed), or "recorded".
//   band: { distances, low, high } or null: an estimated range, shaded.

import { chartWidth, el, hm, num, signed, svgEl } from "./dom.js";
import { t } from "./i18n.js";

const STYLE = {
  main: { stroke: "var(--accent)", width: 2.5 },
  other: { stroke: "var(--pace-usual)", width: 1.25 },
  estimate: { stroke: "var(--time-plan)", width: 2, dash: "6 4" },
  recorded: { stroke: "var(--time-walk)", width: 2.5 },
};

export function timeChart({ series, band = null, label }) {
  const W = chartWidth(), H = 260, L = 62, R = W < 600 ? 16 : 120, T = 12, B = 30;
  const all = series.flatMap((s) => s.values.filter((v) => v != null))
    .concat(band ? band.high.filter((v) => v != null) : []);
  const maxD = Math.max(...series.flatMap((s) => s.distances), ...(band ? band.distances : []));
  const maxT = Math.max(60, ...all);
  if (!all.length || !(maxD > 0)) return null;
  const x = (d) => L + (d / maxD) * (W - L - R);
  const y = (s) => T + (s / maxT) * (H - T - B); // time runs down
  const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", class: "time-chart", "aria-label": label });

  // Grid: hours (or half hours, quarters) down, kilometres across.
  const tStep = [300, 600, 900, 1800, 3600, 7200, 10800].find((s) => maxT / s <= 5) || 21600;
  for (let s = 0; s <= maxT; s += tStep) {
    svg.append(svgEl("line", { x1: L, x2: W - R, y1: y(s), y2: y(s), stroke: "var(--line)", "stroke-width": "0.5" }));
    const tick = svgEl("text", { x: L - 6, y: y(s) + 4, "text-anchor": "end" });
    tick.textContent = hm(s); svg.append(tick);
  }
  const dStep = [100, 250, 500, 1000, 2000, 5000, 10000].find((s) => (s / maxD) * (W - L - R) >= 60) || 20000;
  for (let d = 0; d <= maxD + 1e-6; d += dStep) {
    const tick = svgEl("text", { x: x(d), y: H - 8, "text-anchor": "middle" });
    tick.textContent = num(d / 1000, dStep < 1000 ? 2 : 0, dStep < 1000 ? 1 : 0) + " km"; svg.append(tick);
  }

  if (band) {
    const upper = band.distances.map((d, i) => [d, band.high[i]]).filter(([, v]) => v != null);
    const lower = band.distances.map((d, i) => [d, band.low[i]]).filter(([, v]) => v != null).reverse();
    const pts = [...upper, ...lower].map(([d, v]) => `${x(d).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
    svg.append(svgEl("polygon", { points: pts, fill: "var(--time-plan)", opacity: "0.14" }));
  }
  // The thin lines first, so the labelled ones lie on top.
  const order = [...series].sort((a, b) => (a.style === "other" ? 0 : 1) - (b.style === "other" ? 0 : 1));
  for (const s of order) {
    const st = STYLE[s.style];
    for (const run of runs(s)) {
      svg.append(svgEl("polyline", { points: run.map(([d, v]) => `${x(d).toFixed(1)},${y(v).toFixed(1)}`).join(" "),
        fill: "none", stroke: st.stroke, "stroke-width": String(st.width), "stroke-linejoin": "round",
        ...(st.dash ? { "stroke-dasharray": st.dash } : {}) }));
    }
    if (s.style !== "other" && R > 60) { // direct label at the end, on a wide chart
      const last = lastPoint(s);
      if (last) {
        const text = svgEl("text", { x: x(last[0]) + 6, y: y(last[1]) + 4, class: "end-label" });
        text.textContent = s.end || s.label; svg.append(text);
      }
    }
  }

  // Crosshair and a tooltip with each line's time at the nearest point.
  const cross = svgEl("line", { y1: T, y2: H - B, stroke: "var(--text)", "stroke-width": "1", visibility: "hidden" });
  svg.append(cross);
  const tip = el("div", { class: "chart-tip", hidden: true });
  const box = el("div", { class: "chart-box" }, svg, tip);
  const at = (s, d) => {
    let best = null;
    s.distances.forEach((dd, i) => { if (best == null || Math.abs(dd - d) < Math.abs(s.distances[best] - d)) best = i; });
    return best == null ? null : s.values[best];
  };
  const move = (e) => {
    const r = svg.getBoundingClientRect();
    const d = Math.min(maxD, Math.max(0, ((((e.clientX - r.left) / r.width) * W - L) / (W - L - R)) * maxD));
    cross.setAttribute("x1", x(d)); cross.setAttribute("x2", x(d)); cross.setAttribute("visibility", "visible");
    const rows = series.map((s) => [s.label, at(s, d)]).filter(([, v]) => v != null).sort((a, b) => a[1] - b[1]);
    const shown = rows.slice(0, 8);
    tip.replaceChildren(...[el("strong", {}, "km " + num(d / 1000, 2)),
      ...shown.map(([name, v]) => el("div", {}, `${name}: ${hm(v)}`)),
      rows.length > shown.length ? el("div", { class: "muted" }, t("and {n} more", { n: rows.length - shown.length }))
        : null].filter(Boolean));
    if (band) {
      const i = nearest(band.distances, d);
      if (band.low[i] != null) tip.append(el("div", { class: "muted" }, t("estimated range: {low} to {high}",
        { low: hm(band.low[i]), high: hm(band.high[i]) })));
    }
    tip.hidden = false;
    const px = ((x(d) / W) * r.width);
    tip.style.left = px > r.width * 0.6 ? "" : `${px + 12}px`;
    tip.style.right = px > r.width * 0.6 ? `${r.width - px + 12}px` : "";
  };
  svg.addEventListener("mousemove", move);
  svg.addEventListener("mouseleave", () => { cross.setAttribute("visibility", "hidden"); tip.hidden = true; });
  return box;
}

// The legend: one entry per style in use ("other" walks once).
export function timeLegend(entries) {
  return el("div", { class: "legend" }, ...entries.map(([style, text]) => el("span", {},
    el("span", { class: style === "band" ? "swatch" : "swatch dashed",
      style: style === "band" ? "background: var(--time-plan); opacity: 0.35"
        : STYLE[style].dash ? `background: repeating-linear-gradient(90deg, ${STYLE[style].stroke} 0 5px, transparent 5px 8px)`
          : `background: ${STYLE[style].stroke}` }), text)));
}

// A table of times at a few distances: the chart's twin.
export function timeAt(distances, values, at) {
  return at.map((d) => {
    const i = nearest(distances, d);
    return values?.[i] ?? null;
  });
}

function nearest(list, d) {
  let best = 0;
  list.forEach((v, i) => { if (Math.abs(v - d) < Math.abs(list[best] - d)) best = i; });
  return best;
}

function runs(s) {
  const out = [];
  let cur = [];
  s.values.forEach((v, i) => {
    if (v == null) { if (cur.length > 1) out.push(cur); cur = []; return; }
    cur.push([s.distances[i], v]);
  });
  if (cur.length > 1) out.push(cur);
  return out;
}

function lastPoint(s) {
  for (let i = s.values.length - 1; i >= 0; i--) if (s.values[i] != null) return [s.distances[i], s.values[i]];
  return null;
}

// Differences against a reference method (Phase 24.3): distance across, the
// difference up (longer than the reference) and down (shorter), the
// reference as the zero line. series: [{ label, end, distances, values,
// colour, width }], values in seconds.
export function differenceChart({ series, label, zeroLabel }) {
  const W = chartWidth(), H = 240, L = 62, R = W < 600 ? 16 : 120, T = 12, B = 30;
  const all = series.flatMap((s) => s.values.filter((v) => v != null));
  const maxD = Math.max(...series.flatMap((s) => s.distances));
  if (!all.length || !(maxD > 0)) return null;
  const top = Math.max(300, ...all), bottom = Math.min(-300, ...all);
  const x = (d) => L + (d / maxD) * (W - L - R);
  const y = (s) => T + ((top - s) / (top - bottom)) * (H - T - B);
  const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", class: "time-chart", "aria-label": label });
  const span = top - bottom;
  const tStep = [300, 600, 900, 1800, 3600, 7200].find((s) => span / s <= 6) || 10800;
  for (let s = Math.ceil(bottom / tStep) * tStep; s <= top; s += tStep) {
    svg.append(svgEl("line", { x1: L, x2: W - R, y1: y(s), y2: y(s), stroke: "var(--line)", "stroke-width": "0.5" }));
    const tick = svgEl("text", { x: L - 6, y: y(s) + 4, "text-anchor": "end" });
    tick.textContent = s === 0 ? "0" : signed(s, hm); svg.append(tick);
  }
  const dStep = [100, 250, 500, 1000, 2000, 5000, 10000].find((s) => (s / maxD) * (W - L - R) >= 60) || 20000;
  for (let d = 0; d <= maxD + 1e-6; d += dStep) {
    const tick = svgEl("text", { x: x(d), y: H - 8, "text-anchor": "middle" });
    tick.textContent = num(d / 1000, dStep < 1000 ? 2 : 0, dStep < 1000 ? 1 : 0) + " km"; svg.append(tick);
  }
  svg.append(svgEl("line", { x1: L, x2: W - R, y1: y(0), y2: y(0), stroke: "var(--muted)", "stroke-width": "1.5",
    "stroke-dasharray": "6 4" }));
  const ends = [[y(0), zeroLabel]];
  for (const s of series) {
    for (const run of runs(s)) {
      svg.append(svgEl("polyline", { points: run.map(([d, v]) => `${x(d).toFixed(1)},${y(v).toFixed(1)}`).join(" "),
        fill: "none", stroke: s.colour, "stroke-width": String(s.width || 2), "stroke-linejoin": "round" }));
    }
    const last = lastPoint(s);
    if (last) ends.push([y(last[1]), s.end || s.label]);
  }
  // Direct labels at the right edge, moved apart where lines end close together.
  if (R > 60) {
    ends.sort((a, b) => a[0] - b[0]);
    ends.forEach((e, i) => { if (i && e[0] - ends[i - 1][0] < 14) e[0] = ends[i - 1][0] + 14; });
    for (const [at, text] of ends) {
      const label = svgEl("text", { x: W - R + 6, y: at + 4, class: "end-label" });
      label.textContent = text; svg.append(label);
    }
  }
  const cross = svgEl("line", { y1: T, y2: H - B, stroke: "var(--text)", "stroke-width": "1", visibility: "hidden" });
  svg.append(cross);
  const tip = el("div", { class: "chart-tip", hidden: true });
  const box = el("div", { class: "chart-box" }, svg, tip);
  svg.addEventListener("mousemove", (e) => {
    const r = svg.getBoundingClientRect();
    const d = Math.min(maxD, Math.max(0, ((((e.clientX - r.left) / r.width) * W - L) / (W - L - R)) * maxD));
    cross.setAttribute("x1", x(d)); cross.setAttribute("x2", x(d)); cross.setAttribute("visibility", "visible");
    const rows = series.map((s) => [s.label, s.values[nearest(s.distances, d)]]).filter(([, v]) => v != null)
      .sort((a, b) => b[1] - a[1]);
    tip.replaceChildren(el("strong", {}, "km " + num(d / 1000, 2)),
      ...rows.map(([name, v]) => el("div", {}, `${name}: ${v === 0 ? "0" : signed(v, hm)}`)),
      el("div", { class: "muted" }, t("against {method}", { method: zeroLabel })));
    tip.hidden = false;
    const px = (x(d) / W) * r.width;
    tip.style.left = px > r.width * 0.6 ? "" : `${px + 12}px`;
    tip.style.right = px > r.width * 0.6 ? `${r.width - px + 12}px` : "";
  });
  svg.addEventListener("mouseleave", () => { cross.setAttribute("visibility", "hidden"); tip.hidden = true; });
  return box;
}
