// Play, speed, and a scrubber for a picture that runs by a clock (Phase 24,
// ADR-054): the replay of a walk and the race over a named stretch. Nothing
// moves until Play; with "reduce motion" the clock steps once a second
// instead of animating, and it stops when its box leaves the page.

import { button, el } from "./dom.js";
import { t } from "./i18n.js";

export const SPEEDS = [60, 300, 900];

// total: the clock's end in seconds; show(time) draws the picture at a time;
// alive(): false once the picture is gone. Returns the controls and set(time).
export function player({ total, initial = 300, scrubLabel, show, alive }) {
  let time = 0, playing = false, last = null, timer = null;
  const reduce = matchMedia("(prefers-reduced-motion: reduce)");
  const speed = el("select", { "aria-label": t("Replay speed") },
    ...SPEEDS.map((k) => el("option", { value: String(k) }, t("×{k} ({min} min per second)", { k, min: k / 60 }))));
  speed.value = String(initial);
  const scrub = el("input", { type: "range", min: "0", max: String(Math.round(total)), step: "1", value: "0",
    "aria-label": scrubLabel, class: "replay-scrub" });
  const play = button(t("Play"), () => (playing ? stop() : start()));
  const draw = () => { scrub.value = String(Math.round(time)); show(time); };
  const frame = (stamp) => {
    if (!playing) return;
    if (!alive()) { stop(); return; }
    if (last != null) time = Math.min(total, time + ((stamp - last) / 1000) * Number(speed.value));
    last = stamp;
    draw();
    if (time >= total) { stop(); return; }
    requestAnimationFrame(frame);
  };
  const tick = () => { // reduced motion: one step a second
    if (!alive()) { stop(); return; }
    time = Math.min(total, time + Number(speed.value));
    draw();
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
  scrub.addEventListener("input", () => { time = Number(scrub.value); show(time); });
  const bar = el("div", { class: "row replay-bar" }, play, el("label", {}, t("Speed") + " ", speed), scrub);
  return { bar, stop, set: (v) => { time = Math.min(total, Math.max(0, v)); draw(); } };
}
