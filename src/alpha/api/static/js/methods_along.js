// The duration methods along one hike (Phase 24.3, ADR-054): on the map, the
// line coloured by how far the methods are apart in each kilometre and one
// method's full-hour marks (and the recorded ones of an activity); under the
// map, each method's time minus DIN 33466 against distance. The twins are the
// tables under the chart. Every value comes from GET /tracks/{id}/methods-along;
// the page only draws it.

import { api, state } from "./api.js";
import { el, hm, num, signed, table } from "./dom.js";
import { t } from "./i18n.js";
import { noteText } from "./notes.js";
import { METHODS } from "./scenarios.js";
import { differenceChart } from "./time_chart.js";

// Line colours in a fixed order (DIN 33466 is the zero line); the recorded
// line wears the text colour.
const LINE = { naismith_langmuir: "var(--m-1)", tobler: "var(--m-2)", swiss: "var(--m-3)" };
const END = { din33466: "DIN 33466", naismith_langmuir: "Naismith", tobler: "Tobler", swiss: "Swiss rule" };
const SPREAD = { close: "methods close (the slowest under {close} times the fastest)",
  apart: "methods apart (the slowest {close} to {far} times the fastest)",
  far: "methods far apart (the slowest {far} times the fastest or more)" };
const WIDTH = { close: 3, apart: 4.5, far: 6 };

const label = (name) => t(METHODS[name]?.label || name);
// " · " between the values: in German the comma is the decimal mark.
const kmList = (marks) => (marks.length ? marks.map((d) => num(d / 1000, 1)).join(" · ") : "–");
const diff = (v) => (v == null ? "–" : v === 0 ? "0" : signed(v, hm));
// A table row; numeric[i] right-aligns cell i.
const row = (cells, numeric) => el("tr", {}, ...cells.map((c, i) => el("td", numeric[i] ? { class: "num" } : {}, c)));

const cache = new Map(); // track ID + elevation -> report promise
export function loadMethodsAlong(id) {
  const key = `${id}|${state.elevation}`;
  if (!cache.has(key)) {
    const q = new URLSearchParams({ elevation: state.elevation });
    cache.set(key, api(`/tracks/${id}/methods-along?${q}`));
    cache.get(key).catch(() => cache.delete(key));
  }
  return cache.get(key);
}

// The section under the map: the chart against DIN 33466 and its tables.
export function methodsSection(r) {
  const head = el("h3", {}, t("Duration methods along the way") + " ", el("span", { class: "tag estimated" }, t("estimated")));
  const a = r.along;
  if (!a) return [head, el("p", { class: "muted" }, noteText(r.unknown_reason))];
  const series = a.methods.filter((m) => m.method !== a.reference_method && m.minus_reference_s)
    .map((m) => ({ label: label(m.method), end: t(END[m.method]), distances: a.distances_m, values: m.minus_reference_s,
      colour: LINE[m.method] }));
  if (a.recorded?.minus_reference_s) {
    series.push({ label: t("recorded"), end: t("recorded"), distances: a.distances_m, values: a.recorded.minus_reference_s,
      colour: "var(--text)", width: 2.5 });
  }
  const zero = label(a.reference_method || "din33466");
  const chart = a.reference_method ? differenceChart({ series, zeroLabel: zero,
    label: t("Each method's moving time minus DIN 33466 against distance") }) : null;
  const legend = el("div", { class: "legend" },
    el("span", {}, el("span", { class: "swatch dashed", style: "background: var(--muted)" }), zero),
    ...series.map((s) => el("span", {}, el("span", { class: "swatch", style: `background: ${s.colour}` }), s.label)));
  const rows = a.methods.map((m) => [label(m.method), hm(m.moving_s.at(-1)), diff(m.minus_reference_s?.at(-1)),
    kmList(m.hour_marks_m)]);
  if (a.recorded) {
    rows.push([el("span", {}, t("Recorded moving time") + " ", el("span", { class: "tag observed" }, t("recorded"))),
      hm(a.recorded.moving_s.at(-1)), diff(a.recorded.minus_reference_s?.at(-1)), kmList(a.recorded.hour_marks_m)]);
  }
  const perMethod = table([[t("Method")], [t("Moving time"), true], [t("Against DIN 33466"), true],
    [t("Full hours at km")]], rows.map((r) => row(r, [false, true, true, false])));
  const close = num(a.spread_classes[0], 1), far = num(a.spread_classes[1], 0);
  const perKm = table([[t("From km"), true], [t("To km"), true], [t("Slowest over fastest"), true],
    [t("How far apart")], [t("Fastest")], [t("Slowest")]],
  a.kilometres.map((k) => row([num(k.start_distance_m / 1000, 1), num(k.end_distance_m / 1000, 1),
    k.ratio == null ? "–" : "×" + num(k.ratio, 2), k.spread ? t(SPREAD[k.spread], { close, far }) : "–",
    label(k.fastest), label(k.slowest)], [true, true, true, false, false, false])));
  return [head,
    el("p", { class: "muted" }, t("Above the dashed line a method takes longer than DIN 33466 from the start to that point; below it, less.")),
    ...(chart ? [chart, legend] : []),
    el("div", { class: "scroll" }, perMethod),
    ...a.left_out.map((x) => el("p", { class: "muted" }, label(x.method) + ": " + t("left out") + " (" + noteText(x.reason) + ")")),
    el("details", {}, el("summary", {}, t("Per kilometre: how far the methods are apart")), el("div", { class: "scroll" }, perKm)),
    ...r.notes.map((n) => el("p", { class: "muted" }, noteText(n)))];
}

// Colour the map's line by how far the methods are apart, with a choice of
// whose full hours to mark. Fills the legend; returns false without a map.
export async function colourByMethods(mapModule, r, legend) {
  const a = r?.along;
  if (!a) {
    await mapModule.colourTrack(null);
    await mapModule.showHourMarks([]);
    legend.replaceChildren(el("span", { class: "muted" }, noteText(r?.unknown_reason || "")));
    return false;
  }
  const dark = await mapModule.mapIsDark();
  const close = num(a.spread_classes[0], 1), far = num(a.spread_classes[1], 0);
  const bins = a.kilometres.map((k) => ({ ...k, spread: k.spread || "close" }));
  const drawn = await mapModule.colourTrack(bins, (b) => (dark ? "--spread-dark-" : "--spread-") + b.spread,
    t("Track coloured by how far the duration methods are apart in each kilometre (estimated); the profile below keeps its own colours."),
    (b) => WIDTH[b.spread]);
  if (!drawn) return false;
  const pick = el("select", {}, ...a.methods.map((m) => el("option", { value: m.method }, label(m.method))),
    el("option", { value: "" }, t("none")));
  const marks = () => {
    const m = a.methods.find((x) => x.method === pick.value);
    const est = (m?.hour_marks_m || []).map((d, i) => ({ distance: d, text: `${i + 1} h`, kind: "estimated" }));
    const rec = (a.recorded?.hour_marks_m || []).map((d, i) => ({ distance: d, text: `${i + 1} h`, kind: "recorded" }));
    mapModule.showHourMarks([...est, ...rec]);
  };
  pick.addEventListener("change", marks);
  marks();
  const swatch = (v) => el("span", { class: "swatch", style: `background: var(${(dark ? "--spread-dark-" : "--spread-") + v})` });
  const dot = (v) => el("span", { class: "swatch dot", style: `background: var(${(dark ? "--mark-dark-" : "--mark-") + v})` });
  legend.replaceChildren(
    ...["close", "apart", "far"].map((s) => el("span", {}, swatch(s), t(SPREAD[s], { close, far }))),
    el("label", {}, t("Full hours of") + " ", pick),
    el("span", {}, dot("est"), t("estimated")),
    ...(a.recorded ? [el("span", {}, dot("rec"), t("recorded moving time"))] : []));
  return true;
}
