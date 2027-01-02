// Replay of a walk (Phase 24.4, ADR-054): a dot moves along the line on the
// map, and the profile's cursor with it, by the recorded clock. Nothing moves
// until Play; with "reduce motion" the replay steps once a second instead of
// animating. Stops show as the clock running while the dot stays. Every
// value comes from GET /tracks/{id}/replay (times and distances along the way,
// no coordinates); the twin is the table of times under the bar.

import { api, state } from "./api.js";
import { el, hm, num, table } from "./dom.js";
import { t } from "./i18n.js";
import { noteText } from "./notes.js";
import { player } from "./player.js";

export function loadReplay(id) {
  return api(`/tracks/${id}/replay?${new URLSearchParams({ elevation: state.elevation })}`);
}

// Position at a time since the start: { distance, moving, stopped }, linear
// between the report's samples; a sample pair without moving time is a stop.
function at(s, time) {
  const e = s.elapsed_s;
  let lo = 0, hi = e.length - 1;
  while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (e[mid] <= time) lo = mid; else hi = mid; }
  const span = e[hi] - e[lo];
  const f = span > 0 ? Math.min(1, Math.max(0, (time - e[lo]) / span)) : 1;
  return {
    distance: s.distance_m[lo] + f * (s.distance_m[hi] - s.distance_m[lo]),
    moving: s.moving_s[lo] + f * (s.moving_s[hi] - s.moving_s[lo]),
    stopped: span > 0 && s.moving_s[hi] === s.moving_s[lo],
  };
}

// The bar under the map. onPosition(distance) moves the map's dot and the
// profile's cursor; null hides them.
export function replayBlock(r, onPosition) {
  const head = el("h3", {}, t("Replay of the walk") + " ", el("span", { class: "tag observed" }, t("recorded")));
  const p = r.replay;
  if (!p) return el("div", {}, head, el("p", { class: "muted" }, noteText(r.unknown_reason)));
  const clock = el("span", { class: "replay-clock" });
  const status = el("span", { class: "tag", hidden: true });
  const describe = (time) => {
    const now = at(p.samples, time);
    const text = t("{elapsed} since the start · moving {moving} · km {km}",
      { elapsed: hm(time), moving: hm(now.moving), km: num(now.distance / 1000, 2) });
    return now.stopped ? `${text} · ${t("not moving")}` : text;
  };
  const show = (time) => {
    const now = at(p.samples, time);
    clock.textContent = t("{elapsed} since the start · moving {moving} · km {km}",
      { elapsed: hm(time), moving: hm(now.moving), km: num(now.distance / 1000, 2) });
    status.hidden = !now.stopped;
    status.textContent = t("not moving");
    onPosition(now.distance);
  };
  const controls = player({ total: p.total_elapsed_s, scrubLabel: t("Time since the start"), show,
    valueText: describe, alive: () => box.isConnected });

  const kmRows = p.kilometres.map((k) => el("tr", {}, el("td", { class: "num" }, num(k.distance_m / 1000, 0)),
    el("td", { class: "num" }, hm(k.elapsed_s)), el("td", { class: "num" }, hm(k.moving_s))));
  const stopRows = p.stops.map((s) => el("tr", {}, el("td", { class: "num" }, num(s.distance_m / 1000, 2)),
    el("td", { class: "num" }, hm(s.start_elapsed_s)), el("td", { class: "num" }, hm(s.duration_s)),
    el("td", {}, s.gap ? t("recording gap") : t("stop"))));
  const box = el("div", { class: "replay" },
    head,
    controls.bar,
    el("p", {}, clock, " ", status),
    el("details", {}, el("summary", {}, t("Times along the way")),
      kmRows.length ? el("div", { class: "scroll" }, table([[t("km"), true], [t("Since the start"), true],
        [t("Moving time"), true]], kmRows)) : null,
      el("p", {}, t("Stops of {min} min or more", { min: num(p.stop_min_s / 60, 0) })),
      stopRows.length ? el("div", { class: "scroll" }, table([[t("At km"), true], [t("After"), true],
        [t("Duration"), true], [t("Kind")]], stopRows)) : el("p", { class: "muted" }, t("none"))),
    ...r.notes.map((n) => el("p", { class: "muted" }, noteText(n))));
  clock.textContent = t("{elapsed} since the start · moving {moving} · km {km}",
    { elapsed: hm(0), moving: hm(0), km: num(0, 2) });
  onPosition(0); // the marker at the start: where the replay begins
  return box;
}
