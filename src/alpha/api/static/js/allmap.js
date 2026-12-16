// All hikes on one map (Phase 21.2, ADR-049): every track as a line or as a
// heat map, filtered like the track list. The lines come from GET
// /map/tracks (coordinates, for this page only); names, dates, seasons, and
// efforts from the track list the page already has.

import { state } from "./api.js";
import { SEASONS, seasonColour, seasonLabel } from "./context.js";
import { el, km, metres, trackName } from "./dom.js";
import { mapFailed, mapModule } from "./detail.js";
import { t } from "./i18n.js";

const HIDE_ENDS_M = 500;
const MODE_KEY = "alpha.allmap.mode"; // "lines" or "heat"
const ENDS_KEY = "alpha.allmap.ends"; // "hidden" when the user hid the ends

const stored = (key) => { try { return localStorage.getItem(key); } catch { return null; } };
const keep = (key, value) => { try { localStorage.setItem(key, value); } catch { /* private mode: not kept */ } };

// Kept while the page is open, like the track list's filters.
const filters = { kind: "", year: "", season: "", effort: "", colour: "kind" };

const year = (r) => (r.started_at_utc ? r.started_at_utc.slice(0, 4) : null);

function matches(r) {
  if (filters.kind && r.kind.value !== filters.kind) return false;
  if (filters.year && year(r) !== filters.year) return false;
  if (filters.season && r.season !== filters.season) return false;
  if (filters.effort === "none" ? r.effort : filters.effort && r.effort !== filters.effort) return false;
  return true;
}

// The colour of a line as a CSS expression of the page's tokens.
const KIND_COLOUR = { activity: "var(--accent)", planned: "var(--muted)" };
const COLOUR_OF = {
  kind: (r) => KIND_COLOUR[r.kind.value] || "var(--e-none)",
  season: (r) => seasonColour(r.season),
  effort: (r) => `var(--e-${r.effort || "none"})`,
};

// The legend of the shown tracks only: a colour nobody sees is not listed.
// Planned routes are dashed in every colouring.
function legendFor(colour, shown) {
  const item = (cssColour, text, dashed = false) => el("span", {}, el("span", {
    class: dashed ? "swatch dashed" : "swatch",
    style: dashed ? `background: repeating-linear-gradient(90deg, ${cssColour} 0 5px, transparent 5px 8px)`
      : `background: ${cssColour}` }), text);
  const present = (key) => shown.some(key);
  const items = [];
  if (colour === "season") {
    for (const [v] of SEASONS) if (present((r) => r.season === v)) items.push(item(seasonColour(v), seasonLabel(v)));
    if (present((r) => !r.season)) items.push(item(seasonColour(null), t("no season")));
  } else if (colour === "effort") {
    for (const [v, text] of [["easy", t("easy")], ["normal", t("normal")], ["hard", t("hard")], ["none", t("effort not set")]]) {
      if (present((r) => (r.effort || "none") === v)) items.push(item(`var(--e-${v})`, text));
    }
  } else {
    if (present((r) => r.kind.value === "activity")) items.push(item(KIND_COLOUR.activity, t("activity")));
    if (present((r) => r.kind.value === "planned")) items.push(item(KIND_COLOUR.planned, t("planned"), true));
    if (present((r) => !(r.kind.value in KIND_COLOUR))) items.push(item("var(--e-none)", t("unknown kind")));
  }
  if (colour !== "kind" && present((r) => r.kind.value === "planned")) {
    items.push(item("var(--text)", t("planned route"), true));
  }
  return items;
}

// The heat map's colours, from few to many tracks passing a place.
function heatLegend(ramp) {
  const stops = ramp.map(([at, colour]) => `${colour} ${Math.round(at * 100)}%`).join(", ");
  return [el("span", { class: "heat-scale" }, t("fewer tracks"),
    el("span", { class: "ramp", style: `background: linear-gradient(90deg, ${stops})` }), t("more tracks"))];
}

function select(label, value, options, onChange) {
  const s = el("select", {}, ...options.map(([v, text]) => el("option", { value: v }, text)));
  s.value = value;
  s.addEventListener("change", () => onChange(s.value));
  return el("label", {}, label + " ", s);
}

// "#4 Name" and "2030-04-09 · 13.04 km · ↑ 896 m", from the track list.
function describe(item) {
  const r = item.record, s = item.summary;
  const detail = [r.started_at_utc ? r.started_at_utc.slice(0, 10) : t(r.kind.value), km(s.distance_m.value),
    s.ascent_m.value == null ? null : "↑ " + metres(s.ascent_m.value)].filter(Boolean).join(" · ");
  return { name: trackName(r), detail };
}

export function renderAllMap(view) {
  const records = state.tracks.map((i) => i.record);
  const byId = new Map(records.map((r) => [r.id, r]));
  const items = new Map(state.tracks.map((i) => [i.record.id, i]));
  const years = [...new Set(records.map(year).filter(Boolean))].sort().reverse();
  let mode = stored(MODE_KEY) === "heat" ? "heat" : "lines";
  let hideEnds = stored(ENDS_KEY) === "hidden";
  let module = null, spacing = null;

  // MapLibre needs colour values, not var(): resolve each expression once.
  const resolved = new Map();
  const colourValue = (expression) => {
    if (!resolved.has(expression)) {
      // forced-color-adjust: forced colours would replace the colour read here.
      const probe = el("span", { style: `color: ${expression}; forced-color-adjust: none` });
      document.body.append(probe);
      resolved.set(expression, getComputedStyle(probe).color);
      probe.remove();
    }
    return resolved.get(expression);
  };

  const count = el("p", { class: "muted", role: "status" });
  const note = el("p", { class: "muted" });
  const legend = el("div", { class: "legend" });
  const box = el("div", { class: "map all-map" });
  // Every shown track as a link: the way to a track without the map (UX
  // review 21.4, keyboard and screen readers); focus or hover highlights it.
  const listTitle = el("summary", {});
  const shownList = el("ul", { class: "shown-tracks-list" });
  const shownTracks = el("details", { class: "shown-tracks" }, listTitle, shownList);
  const modeButtons = [["lines", t("Lines")], ["heat", t("Heat map")]].map(([value, text]) => {
    const b = el("button", { type: "button", "aria-pressed": String(mode === value) }, text);
    b.addEventListener("click", () => {
      mode = value;
      keep(MODE_KEY, mode);
      for (const other of modeButtons) other.setAttribute("aria-pressed", String(other === b));
      redraw(false);
    });
    return b;
  });
  const ends = el("input", { type: "checkbox" });
  ends.checked = hideEnds;
  ends.addEventListener("change", () => {
    hideEnds = ends.checked;
    keep(ENDS_KEY, hideEnds ? "hidden" : "shown");
    redraw(false);
  });
  const colourSelect = select(t("Colour"), filters.colour,
    [["kind", t("by kind")], ["season", t("by season")], ["effort", t("by effort")]],
    (v) => { filters.colour = v; redraw(false); });

  const controls = el("div", { class: "all-map-controls" },
    select(t("Kind"), filters.kind, [["", t("all kinds")], ["activity", t("activities")], ["planned", t("planned routes")]],
      (v) => { filters.kind = v; redraw(true); }),
    select(t("Year"), filters.year, [["", t("all years")], ...years.map((y) => [y, y])],
      (v) => { filters.year = v; redraw(true); }),
    select(t("Season"), filters.season, [["", t("all seasons")], ...SEASONS.map(([v]) => [v, seasonLabel(v)])],
      (v) => { filters.season = v; redraw(true); }),
    select(t("Effort"), filters.effort,
      [["", t("all efforts")], ["easy", t("easy")], ["normal", t("normal")], ["hard", t("hard")], ["none", t("effort not set")]],
      (v) => { filters.effort = v; redraw(true); }),
    el("span", { class: "segmented", role: "group", "aria-label": t("Show as") }, ...modeButtons),
    colourSelect,
    el("label", { title: t("Leaves out the first and last {m} m of every line, for a picture that does not show "
      + "where your hikes start and end. Only the drawing changes.", { m: HIDE_ENDS_M }) },
      ends, " " + t("Hide the ends ({m} m)", { m: HIDE_ENDS_M })));

  view.replaceChildren(el("div", { class: "page wide" },
    el("section", { class: "card" },
      el("h2", {}, t("All hikes on one map")),
      el("p", { class: "muted" }, t("Every track you stored, on the offline map. Choose which ones with the filters; "
        + "hover a line for its name and click it to open the track.")),
      controls, count, box, legend, shownTracks, note)));

  if (!records.length) {
    note.textContent = t("No tracks yet: import GPX or FIT files with “Import…”.");
    box.hidden = true;
    shownTracks.hidden = true;
    controls.hidden = true; // nothing to filter
    return;
  }

  // Newest first, like the track list's dates.
  function fillList(drawn) {
    const shown = records.filter((r) => drawn.has(r.id))
      .sort((a, b) => (b.started_at_utc || "").localeCompare(a.started_at_utc || "") || b.id - a.id);
    listTitle.textContent = t("Shown tracks ({n})", { n: shown.length });
    shownList.replaceChildren(...shown.map((r) => {
      const { name, detail } = describe(items.get(r.id));
      const link = el("a", { href: `#/track/${r.id}/map` }, name);
      for (const [on, id] of [["mouseenter", r.id], ["focus", r.id], ["mouseleave", null], ["blur", null]]) {
        link.addEventListener(on, () => module?.highlightTrack(id));
      }
      return el("li", {}, link, " ", el("span", { class: "muted" }, detail));
    }));
  }

  let basemapText = "";
  function redraw(fit) {
    const ids = new Set(records.filter(matches).map((r) => r.id));
    colourSelect.hidden = mode === "heat";
    if (!module) return;
    const colourOf = (id) => colourValue(COLOUR_OF[filters.colour](byId.get(id)));
    const dashedOf = (id) => byId.get(id).kind.value === "planned";
    const drawn = module.drawAllTracks(ids, mode, colourOf, dashedOf, hideEnds ? HIDE_ENDS_M : 0, fit);
    const tooShort = ids.size - drawn.size;
    legend.replaceChildren(...(mode === "heat" ? heatLegend(module.heatRamp())
      : legendFor(filters.colour, records.filter((r) => drawn.has(r.id)))));
    fillList(drawn);
    const parts = [t("{n} of {total} tracks shown", { n: drawn.size, total: records.length })];
    if (tooShort) {
      parts.push(t("{k} shorter than {km} km left out while the ends are hidden",
        { k: tooShort, km: (2 * HIDE_ENDS_M) / 1000 }));
    }
    if (!ids.size) parts.push(t("No track matches these filters."));
    count.textContent = parts.join(" · ");
    note.textContent = (mode === "heat"
      ? t("The colour shows how many of the shown tracks pass a place: every {m} m along each track counts once.", { m: spacing })
      : t("Each line is one track; planned routes are dashed.")) + basemapText;
  }

  count.textContent = t("Loading…");
  Promise.all([mapModule, fetch("/map/tracks").then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))])
    .then(async ([m, lines]) => {
      const shown = await m.showAllTracks(box, note, lines,
        (id) => (items.has(id) ? describe(items.get(id)) : { name: `#${id}`, detail: "" }),
        (id) => { location.hash = `#/track/${id}/map`; });
      if (!shown) { count.textContent = ""; return; }
      module = m;
      spacing = lines.spacing_m;
      basemapText = await m.allTracksNote();
      redraw(true);
    })
    .catch((e) => { count.textContent = ""; mapFailed(note, e); });
}
