// Replay of a walk (Phase 24.4, ADR-054): a dot moves along the line on the
// map, and the profile's cursor with it, by the recorded clock. Nothing moves
// until Play; with "reduce motion" the replay steps once a second instead of
// animating. Stops show as the clock running while the dot stays. Every
// value comes from GET /tracks/{id}/replay (times and distances along the way,
// no coordinates); the twin is the table of times under the bar.

import { api, state } from "./api.js";
import { button, el, hm, num, table } from "./dom.js";
import { t } from "./i18n.js";
import { noteText } from "./notes.js";

const SPEEDS = [60, 300, 900];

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
  const total = p.total_elapsed_s;
  let time = 0, playing = false, last = null, timer = null;
  const reduce = matchMedia("(prefers-reduced-motion: reduce)");

  const speed = el("select", { "aria-label": t("Replay speed") },
    ...SPEEDS.map((k) => el("option", { value: String(k) }, t("×{k} ({min} min per second)", { k, min: k / 60 }))));
  speed.value = "300";
  const scrub = el("input", { type: "range", min: "0", max: String(Math.round(total)), step: "1", value: "0",
    "aria-label": t("Time since the start"), class: "replay-scrub" });
  const clock = el("span", { class: "replay-clock" });
  const status = el("span", { class: "tag", hidden: true });
  const play = button(t("Play"), () => (playing ? stop() : start()));

  const show = () => {
    const now = at(p.samples, time);
    clock.textContent = t("{elapsed} since the start · moving {moving} · km {km}",
      { elapsed: hm(time), moving: hm(now.moving), km: num(now.distance / 1000, 2) });
    status.hidden = !now.stopped;
    status.textContent = t("not moving");
    scrub.value = String(Math.round(time));
    onPosition(now.distance);
  };
  const frame = (stamp) => {
    if (!playing) return;
    if (!box.isConnected) { stop(); return; }
    if (last != null) time = Math.min(total, time + ((stamp - last) / 1000) * Number(speed.value));
    last = stamp;
    show();
    if (time >= total) { stop(); return; }
    requestAnimationFrame(frame);
  };
  const tick = () => { // reduced motion: one step a second
    if (!box.isConnected) { stop(); return; }
    time = Math.min(total, time + Number(speed.value));
    show();
    if (time >= total) stop();
  };
  function start() {
    if (time >= total) time = 0;
    playing = true; last = null;
    play.textContent = t("Pause");
    if (reduce.matches) timer = setInterval(tick, 1000);
    else requestAnimationFrame(frame);
  }
  function stop() {
    playing = false;
    clearInterval(timer); timer = null;
    play.textContent = t("Play");
  }
  scrub.addEventListener("input", () => { time = Number(scrub.value); show(); });

  const kmRows = p.kilometres.map((k) => el("tr", {}, el("td", { class: "num" }, num(k.distance_m / 1000, 0)),
    el("td", { class: "num" }, hm(k.elapsed_s)), el("td", { class: "num" }, hm(k.moving_s))));
  const stopRows = p.stops.map((s) => el("tr", {}, el("td", { class: "num" }, num(s.distance_m / 1000, 2)),
    el("td", { class: "num" }, hm(s.start_elapsed_s)), el("td", { class: "num" }, hm(s.duration_s)),
    el("td", {}, s.gap ? t("recording gap") : t("stop"))));
  const box = el("div", { class: "replay" },
    head,
    el("div", { class: "row replay-bar" }, play, el("label", {}, t("Speed") + " ", speed), scrub),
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
  return box;
}
