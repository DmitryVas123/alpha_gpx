// Named stretches (Phase 23.4, ADR-053): the list, and every walk over one
// with its times and a chart of the speed factor by date. Every value comes
// from /stretches; the page draws and edits names only.
//   #/stretches        the list
//   #/stretches/ID     one stretch and every walk over it

import { api, elevationQuery } from "./api.js";
import { button, chartWidth, el, hm, km, metres, num, seriesNote, showError, svgEl, table } from "./dom.js";
import { t } from "./i18n.js";
import { issueLabel, noteText } from "./notes.js";
import { timeAt, timeChart, timeLegend } from "./time_chart.js";

const send = (path, method, body) => api(path, {
  method, headers: { "Content-Type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body),
});
const date = (w) => (w.started_at_utc ? w.started_at_utc.slice(0, 10) : t("undated"));
const factor = (v) => (v == null ? "–" : "×" + num(v, 2));
// A value that rounds to 0 m has no sign: "0 m", not "−0 m".
const sign = (mark, v) => (Math.round(v) === 0 ? metres(0) : `${mark}${metres(v)}`);
const elevation = (s) => (s.ascent_m == null ? t("elevation unknown")
  : `${sign("+", s.ascent_m)} / ${sign("−", s.descent_m)}`);

function source(s) {
  const plan = s.source_kind === "planned";
  if (s.source_track_id == null) return plan ? t("from a deleted planned route") : t("from a deleted activity");
  return el("span", {}, (plan ? t("from the planned route") : t("from the activity")) + " ",
    el("a", { href: `#/track/${s.source_track_id}/map` }, `#${s.source_track_id}`),
    ` (${num(s.start_distance_m / 1000, 2)}–${num(s.end_distance_m / 1000, 2)} km)`);
}

// --- the list -------------------------------------------------------------------------
export async function renderStretches(container, id) {
  if (id != null) { renderStretch(container, id); return; }
  const body = el("div", {}, el("p", { class: "muted" }, t("Loading…")));
  container.replaceChildren(el("div", { class: "page" }, el("section", { class: "card" },
    el("h2", {}, t("Named stretches")),
    el("p", { class: "muted" }, t("A stretch you saved under a name, and every walk over it. Save one in the "
      + "stretch panel of a track (Map & profile): drag across the profile, then “Save as named stretch”.")),
    body)));
  let r;
  try { r = await api("/stretches"); } catch (e) { showError(body, e); return; }
  body.replaceChildren(r.stretches.length
    ? el("ul", { class: "trip-list" }, ...r.stretches.map((s) => el("li", {},
      el("a", { href: `#/stretches/${s.id}` }, s.name), " ",
      el("span", { class: "muted" }, `${km(s.distance_m)} · ${elevation(s)} · `, source(s)))))
    : el("p", { class: "empty" }, t("No named stretches yet.")));
}

// --- one stretch ----------------------------------------------------------------------
async function renderStretch(container, id) {
  const body = el("div", {}, el("p", { class: "muted" }, t("Loading…")));
  container.replaceChildren(el("div", { class: "page wide" }, el("section", { class: "card" },
    el("div", { class: "row no-print" }, el("a", { href: "#/stretches" }, t("All named stretches"))),
    body)));
  let r;
  try { r = await api(`/stretches/${id}?${elevationQuery()}`); } catch (e) { showError(body, e); return; }
  const s = r.stretch;
  const error = el("p", { class: "error", hidden: true });
  const fail = (e) => { error.textContent = e.message; error.hidden = false; };
  const name = el("input", { type: "text", maxlength: "200", value: s.name, "aria-label": t("Stretch name") });
  const rename = button(t("Rename"), () => {
    error.hidden = true;
    if (!name.value.trim()) { fail(new Error(t("A named stretch needs a name."))); return; }
    send(`/stretches/${s.id}`, "PATCH", { name: name.value })
      .then(() => renderStretch(container, id)).catch(fail);
  });
  const remove = button(t("Delete stretch…"), () => {
    if (!confirm(t("Delete the named stretch {name}? The tracks stay.", { name: s.name }))) return;
    send(`/stretches/${s.id}`, "DELETE").then(() => { location.hash = "#/stretches"; }).catch(fail);
  }, { class: "danger" });
  const walks = r.walks;
  body.replaceChildren(
    el("h2", { tabindex: "-1" }, s.name, " ", el("span", { class: "tag" }, t("calculated"))),
    el("p", { class: "muted" }, `${km(s.distance_m)} · ${elevation(s)} · `, source(s)),
    el("div", { class: "row no-print" }, name, rename, remove),
    error,
    el("p", {}, walks.length === 1 ? t("Walked once (checked {n} activities).", { n: r.activities_compared })
      : t("Walked {count} times (checked {n} activities).", { count: walks.length, n: r.activities_compared })),
    ...(walks.length ? [chart(r), walkTable(r), ...timeSection(r)]
      : [el("p", { class: "empty" }, t("No activity went over this stretch yet."))]),
    ...leftOut(r),
    seriesNote(r.elevation_series),
    el("ul", { class: "notes" }, ...r.notes.map((n) => el("li", {}, noteText(n)))));
}

function versusMedian(w) {
  if (w.ratio_to_median == null) return "–";
  const text = num(w.ratio_to_median, 2);
  return w.beyond_chance ? el("strong", {}, t("{text} (beyond chance)", { text })) : text;
}

function walkTable(r) {
  const rows = r.walks.flatMap((w) => [
    el("tr", {},
      el("td", {}, el("a", { href: `#/track/${w.track_id}/map` }, `#${w.track_id} ${w.name || t("(unnamed)")}`)),
      el("td", {}, date(w)),
      el("td", { class: "num" }, hm(w.moving_s)),
      el("td", { class: "num" }, factor(w.speed_factor)),
      el("td", { class: "num" }, versusMedian(w)),
      el("td", { class: "num" }, w.elapsed_s == null ? "–" : hm(w.elapsed_s)),
      el("td", { class: "num" }, w.speed_m_s == null ? "–" : num(w.speed_m_s * 3.6, 1)),
      el("td", { class: "num" }, w.ascent_m_h == null ? "–" : num(w.ascent_m_h, 0)),
      el("td", { class: "num" }, `${num(w.from_m / 1000, 2)}–${num(w.to_m / 1000, 2)}`),
      el("td", {}, w.effort ? t(w.effort) : "–")),
    ...w.warnings.map((x) => el("tr", { class: "muted" }, el("td", { colspan: "10" },
      t("{issue} in this stretch: {n}", { issue: issueLabel(x.code), n: String(x.count) })))),
  ]);
  return el("div", { class: "scroll" }, table(
    // The point of the view first: moving time, speed factor, against the median
    // (on a phone the later columns scroll).
    [[t("Activity")], [t("Date")], [t("Moving time"), true], [t("Speed factor"), true], [t("Against the median"), true],
      [t("Elapsed"), true], [t("km/h"), true], [t("m/h"), true], [t("km on the walk"), true], [t("Effort")]],
    rows));
}

// The speed factor of each walk in walking order (dates are not evenly
// spaced), with the chance range around the median shaded when there are
// enough walks for one.
function chart(r) {
  const known = r.walks.filter((w) => w.speed_factor != null);
  if (!known.length) return el("p", { class: "muted" }, t("No walk has a speed factor (no elevation)."));
  const W = chartWidth(), H = 220, L = 70, R = 20, T = 14, B = 40, PAD = W < 600 ? 24 : 50;
  const median = known.find((w) => w.ratio_to_median != null);
  const centre = median ? median.speed_factor / median.ratio_to_median : null;
  const [low, high] = r.chance_range;
  const values = known.map((w) => w.speed_factor).concat(centre ? [centre * low, centre * high] : []);
  const lo = Math.min(...values) * 0.95, hi = Math.max(...values) * 1.05;
  const span = W - L - R - 2 * PAD;
  const x = (i) => L + PAD + (r.walks.length === 1 ? span / 2 : (i * span) / (r.walks.length - 1));
  const y = (v) => T + ((hi - v) / (hi - lo)) * (H - T - B);
  const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": t("Speed factor of each walk over the stretch, in walking order") });
  if (centre) {
    svg.append(svgEl("rect", { x: L, width: W - L - R, y: y(centre * high), height: y(centre * low) - y(centre * high),
      fill: "var(--accent)", opacity: "0.12" }));
    svg.append(svgEl("line", { x1: L, x2: W - R, y1: y(centre), y2: y(centre), stroke: "var(--muted)", "stroke-dasharray": "3 4" }));
    const label = svgEl("text", { x: W - R, y: y(centre * high) - 4, "text-anchor": "end" });
    label.textContent = t("day-to-day range"); svg.append(label);
  }
  for (const v of [lo / 0.95, hi / 1.05]) {
    const tick = svgEl("text", { x: L - 8, y: y(v) + 4, "text-anchor": "end" }); tick.textContent = "×" + num(v, 2); svg.append(tick);
  }
  r.walks.forEach((w, i) => {
    const label = svgEl("text", { x: x(i), y: H - 12, "text-anchor": "middle" }); label.textContent = date(w); svg.append(label);
    if (w.speed_factor == null) return;
    const dot = svgEl("circle", { cx: x(i), cy: y(w.speed_factor), r: 6,
      fill: w.beyond_chance ? "var(--accent)" : "var(--muted)" });
    const title = svgEl("title");
    title.textContent = t("{date}: ×{f}, moving {time}", { date: date(w), f: num(w.speed_factor, 2), time: hm(w.moving_s) });
    dot.append(title); svg.append(dot);
  });
  return el("figure", {}, svg, el("figcaption", { class: "muted" }, centre
    ? t("Speed factor (DIN 33466 time / moving time) of each walk; the band is {low}–{high} times the median, "
      + "the day-to-day range on generated walks. Highlighted: beyond it.", { low: num(low, 2), high: num(high, 2) })
    : t("Speed factor (DIN 33466 time / moving time) of each walk; with {n} or more walks the day-to-day range is shown.",
      { n: r.min_walks_for_chance })));
}

// Time against distance (Phase 24.2): every walk's moving time from the
// stretch's start, its own part scaled to the stretch's length; the latest
// walk highlighted. Twin: the table of times at a quarter, half, three
// quarters, and the end.
function timeSection(r) {
  const walks = r.walks.filter((w) => w.moving_s_along);
  if (!walks.length) return [];
  const latest = walks[walks.length - 1];
  const name = (w) => `${date(w)} #${w.track_id}`;
  const chart = timeChart({
    label: t("Moving time against distance over the stretch, one line per walk"),
    series: walks.map((w) => ({ label: name(w), distances: r.along_distances_m, values: w.moving_s_along,
      style: w === latest ? "main" : "other" })),
  });
  const length = r.along_distances_m.at(-1);
  const at = [0.25, 0.5, 0.75, 1].map((f) => f * length);
  const rows = walks.map((w) => el("tr", {}, el("td", {}, w === latest ? el("strong", {}, name(w)) : name(w)),
    ...timeAt(r.along_distances_m, w.moving_s_along, at).map((v) => el("td", { class: "num" }, hm(v)))));
  return [
    el("h3", {}, t("Time against distance") + " ", el("span", { class: "tag observed" }, t("observed"))),
    chart,
    timeLegend([["main", t("the latest walk")], ...(walks.length > 1 ? [["other", t("earlier walks")]] : [])]),
    el("p", { class: "muted" }, t("Distance across, moving time down: a steeper line is a slower part. Each walk's "
      + "part is scaled to the stretch's length; stops are left out.")),
    el("div", { class: "scroll" }, table([[t("Walk")], ...at.map((d) => [km(d), true])], rows)),
  ].filter(Boolean);
}

function leftOut(r) {
  if (!r.left_out.length) return [];
  return [el("h4", {}, t("Not included")), el("ul", { class: "notes" }, ...r.left_out.map((x) =>
    el("li", {}, `#${x.track_id} ${x.name || t("(unnamed)")}: ${noteText(x.reason)}`)))];
}

// Under a stretch shown on a track's profile: save it under a name.
export function saveStretchForm(trackId, range) {
  const name = el("input", { type: "text", maxlength: "200", placeholder: t("Name"), "aria-label": t("Stretch name") });
  const result = el("p", { class: "muted", role: "status" });
  const save = el("button", { type: "submit" }, t("Save as named stretch"));
  const form = el("form", { class: "row no-print" }, name, save);
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    if (!name.value.trim()) { result.className = "error"; result.textContent = t("A named stretch needs a name."); name.focus(); return; }
    send(`/stretches?${elevationQuery()}`, "POST",
      { track_id: trackId, from_m: range.from_m, to_m: range.to_m, name: name.value })
      .then((s) => {
        result.className = "muted";
        result.replaceChildren(t("Saved as {name}.", { name: s.name }) + " ",
          el("a", { href: `#/stretches/${s.id}` }, t("Every walk over it")));
        name.value = "";
      })
      .catch((err) => { result.className = "error"; result.textContent = err.message; });
  });
  return el("div", {}, form, result);
}
