// All hikes on one map (Phase 21.2, ADR-049): every track as a line or as a
// heat map, filtered like the track list, and by a range of months that
// Play moves on month by month (Phase 24.6, ADR-054; the twin is the table
// of tracks per year). The lines come from GET
// /map/tracks (coordinates, for this page only); names, dates, seasons, and
// efforts from the track list the page already has.

import { api, state } from "./api.js";
import { SEASONS, seasonColour, seasonLabel } from "./context.js";
import { button, el, km, metres, num, table, trackName } from "./dom.js";
import { END_CUT_MAX_M, END_CUT_MIN_M, endCut_m } from "./lines.js";
import { mapFailed, mapModule } from "./detail.js";
import { currentLanguage, t } from "./i18n.js";

const MODE_KEY = "alpha.allmap.mode"; // "lines" or "heat"
const ENDS_KEY = "alpha.allmap.ends"; // "hidden" when the user hid the ends

const stored = (key) => { try { return localStorage.getItem(key); } catch { return null; } };
const keep = (key, value) => { try { localStorage.setItem(key, value); } catch { /* private mode: not kept */ } };

// Kept while the page is open, like the track list's filters.
// from/to: months ("2026-05") of the time range; "" is open (then undated
// tracks are shown too).
const filters = { kind: "", year: "", season: "", effort: "", colour: "kind", from: "", to: "" };

// The lines of the profile's tracks, kept while the page is open: fetched
// again when the set of tracks changed (an import, a delete) or after
// forgetMapLines() (a profile switch). Going back to the view keeps the
// map where it was.
let cache = null; // { key, lines: Promise, module }
export function forgetMapLines() { cache = null; }
const keyOf = (records) => records.map((r) => r.id).sort((a, b) => a - b).join(",");

const year = (r) => (r.started_at_utc ? r.started_at_utc.slice(0, 4) : null);
const month = (r) => (r.started_at_utc ? r.started_at_utc.slice(0, 7) : null);
const timeSet = () => Boolean(filters.from || filters.to);

// Every month from the first dated track's to the last one's, empty ones
// included, so Play moves on evenly.
function monthsOf(records) {
  const known = records.map(month).filter(Boolean).sort();
  if (!known.length) return [];
  const out = [];
  let [y, m] = known[0].split("-").map(Number);
  const [ly, lm] = known.at(-1).split("-").map(Number);
  while (y < ly || (y === ly && m <= lm)) {
    out.push(`${y}-${String(m).padStart(2, "0")}`);
    m += 1; if (m > 12) { m = 1; y += 1; }
  }
  return out;
}
const monthLabel = (ym) => {
  const [y, m] = ym.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, 1)).toLocaleDateString(currentLanguage() === "de" ? "de-DE" : "en-US",
    { year: "numeric", month: "short", timeZone: "UTC" });
};

// Colour by year: one hue, older lighter on a light map and darker on a dark
// one, so the newest stands out. Four steps stay apart on every map
// background (checked for colour vision): the newest three years, and the
// older ones together ("2023 and earlier").
const YEAR_RAMP = { light: ["#519ced", "#257de0", "#1b64be", "#0e3d7e"], dark: ["#1757ac", "#338ced", "#84b9f3", "#cce3fd"] };
function yearGroups(years) {
  const sorted = [...years].sort();
  if (sorted.length <= 4) return sorted.map((y, i) => ({ years: [y], label: y, step: i + 4 - sorted.length }));
  const older = sorted.slice(0, -3);
  return [{ years: older, label: t("{year} and earlier", { year: older.at(-1) }), step: 0 },
    ...sorted.slice(-3).map((y, i) => ({ years: [y], label: y, step: i + 1 }))];
}

function matches(r) {
  if (timeSet()) {
    const m = month(r);
    if (!m || (filters.from && m < filters.from) || (filters.to && m > filters.to)) return false;
  }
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
  year: (r, years) => {
    const group = years.groups.find((g) => g.years.includes(year(r)));
    return group ? years.ramp[group.step] : "var(--e-none)";
  },
};

// The legend of the shown tracks only: a colour nobody sees is not listed.
// Planned routes are dashed in every colouring.
function legendFor(colour, shown, years) {
  const item = (cssColour, text, dashed = false) => el("span", {}, el("span", {
    class: dashed ? "swatch dashed" : "swatch",
    style: dashed ? `background: repeating-linear-gradient(90deg, ${cssColour} 0 5px, transparent 5px 8px)`
      : `background: ${cssColour}` }), text);
  const present = (key) => shown.some(key);
  const items = [];
  if (colour === "season") {
    for (const [v] of SEASONS) if (present((r) => r.season === v)) items.push(item(seasonColour(v), seasonLabel(v)));
    if (present((r) => !r.season)) items.push(item(seasonColour(null), t("no season")));
  } else if (colour === "year") {
    for (const g of years.groups) if (present((r) => g.years.includes(year(r)))) items.push(item(years.ramp[g.step], g.label));
    if (present((r) => !year(r))) items.push(item("var(--e-none)", t("no date")));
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

// The twin of the time slider: how many of the shown tracks each year has,
// and their distance.
function perYear(shown, items) {
  const rows = new Map();
  for (const r of shown) {
    const key = year(r) || "";
    const row = rows.get(key) || { n: 0, m: 0 };
    row.n += 1; row.m += items.get(r.id)?.summary.distance_m.value || 0;
    rows.set(key, row);
  }
  const keys = [...rows.keys()].sort((a, b) => (a === "" ? 1 : b === "" ? -1 : b.localeCompare(a)));
  return table([[t("Year")], [t("Tracks"), true], [t("Distance"), true]],
    keys.map((k) => el("tr", {}, el("td", {}, k || t("no date")), el("td", { class: "num" }, String(rows.get(k).n)),
      el("td", { class: "num" }, km(rows.get(k).m)))));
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
  const yearList = [...new Set(records.map(year).filter(Boolean))].sort().reverse();
  let mode = stored(MODE_KEY) === "heat" ? "heat" : "lines";
  let hideEnds = stored(ENDS_KEY) === "hidden";
  let module = null, spacing = null;
  const years = { groups: yearGroups(new Set(records.map(year).filter(Boolean))), ramp: YEAR_RAMP.light };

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
  const basemap = el("p", { class: "muted small" });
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
    endsHint.hidden = !hideEnds;
    keep(ENDS_KEY, hideEnds ? "hidden" : "shown");
    redraw(false);
  });
  const filterSelects = [];
  const filter = (label, name, options) => {
    const s = select(label, filters[name], options, (v) => { filters[name] = v; redraw(true); });
    filterSelects.push([name, s.querySelector("select")]);
    return s;
  };
  const colourSelect = select(t("Colour"), filters.colour,
    [["kind", t("by kind")], ["season", t("by season")], ["effort", t("by effort")], ["year", t("by year")]],
    (v) => { filters.colour = v; redraw(false); });

  const controls = el("div", { class: "all-map-controls" },
    filter(t("Kind"), "kind", [["", t("all kinds")], ["activity", t("activities")], ["planned", t("planned routes")]]),
    filter(t("Year"), "year", [["", t("all years")], ...yearList.map((y) => [y, y])]),
    filter(t("Season"), "season", [["", t("all seasons")], ...SEASONS.map(([v]) => [v, seasonLabel(v)])]),
    filter(t("Effort"), "effort",
      [["", t("all efforts")], ["easy", t("easy")], ["normal", t("normal")], ["hard", t("hard")], ["none", t("effort not set")]]),
    el("span", { class: "segmented", role: "group", "aria-label": t("Show as") }, ...modeButtons),
    colourSelect,
    el("label", {}, ends, " " + t("Hide start and end")));
  // The time range: two sliders over the months, and Play moving the end on
  // month by month (one month a second with "reduce motion", which never
  // animates anyway: each step is a redraw).
  const months = monthsOf(records);
  const at = (value, fallback) => Math.max(0, months.indexOf(value) === -1 ? fallback : months.indexOf(value));
  const range = (label, value) => el("input", { type: "range", min: "0", max: String(Math.max(0, months.length - 1)),
    step: "1", value: String(value), "aria-label": label });
  const fromInput = range(t("From month"), at(filters.from, 0));
  const toInput = range(t("To month"), at(filters.to, months.length - 1));
  const fromText = el("span", { class: "month" }), toText = el("span", { class: "month" });
  const reduce = matchMedia("(prefers-reduced-motion: reduce)");
  let timer = null;
  const setTime = () => {
    let a = Number(fromInput.value), b = Number(toInput.value);
    if (a > b) { if (document.activeElement === fromInput) b = a; else a = b; fromInput.value = a; toInput.value = b; }
    filters.from = a > 0 ? months[a] : "";
    filters.to = b < months.length - 1 ? months[b] : "";
    fromText.textContent = months.length ? monthLabel(months[a]) : "";
    toText.textContent = months.length ? monthLabel(months[b]) : "";
    fromInput.setAttribute("aria-valuetext", fromText.textContent);
    toInput.setAttribute("aria-valuetext", toText.textContent);
  };
  // While playing, the count line is quiet (not one announcement a step); it
  // speaks again, once, when Play stops.
  const stopPlay = () => {
    if (!timer) return;
    clearInterval(timer); timer = null;
    playButton.textContent = t("Play by month");
    count.removeAttribute("aria-live");
    count.textContent = count.textContent; // said once, now
  };
  const playButton = button(t("Play by month"), () => {
    if (timer) { stopPlay(); return; }
    if (Number(toInput.value) >= months.length - 1) toInput.value = fromInput.value;
    playButton.textContent = t("Pause");
    count.setAttribute("aria-live", "off");
    const step = () => {
      if (!box.isConnected) { // left the page while playing: back to the whole range
        clearInterval(timer); timer = null; filters.to = "";
        return;
      }
      setTime(); redraw(false);
      if (Number(toInput.value) >= months.length - 1) { stopPlay(); return; }
      toInput.value = String(Number(toInput.value) + 1);
    };
    step();
    timer = setInterval(step, reduce.matches ? 1000 : 600);
  });
  for (const input of [fromInput, toInput]) input.addEventListener("input", () => { stopPlay(); setTime(); redraw(false); });
  setTime();
  const timeControls = el("div", { class: "all-map-controls time-range", hidden: months.length < 2 },
    el("label", {}, t("From") + " ", fromInput, " ", fromText),
    el("label", {}, t("To") + " ", toInput, " ", toText),
    playButton);
  const yearTitle = el("summary", {});
  const yearTable = el("div", { class: "scroll" });
  const tracksPerYear = el("details", { class: "shown-tracks" }, yearTitle, yearTable);

  const endsHint = el("p", { class: "muted small", hidden: !hideEnds },
    t("The first and last {min} to {max} m of every track are not drawn (a fixed length for each track), "
      + "so the picture does not show where your hikes start and end. Where many tracks start at the same place, "
      + "the gap they leave around it can still give it away. Only the drawing changes.",
    { min: END_CUT_MIN_M, max: END_CUT_MAX_M }));

  view.replaceChildren(el("div", { class: "page wide" },
    el("section", { class: "card" },
      el("h2", {}, t("All hikes on one map")),
      el("p", { class: "muted" }, t("All your stored tracks on one map; the filters choose which ones appear. "
        + "Tap or click a line to open its track (where lines overlap, you choose from a list); "
        + "the list under the map has every shown track.")),
      controls, timeControls, endsHint, count, basemap, box, legend, shownTracks, tracksPerYear, note)));

  if (!records.length) {
    note.textContent = t("No tracks yet: import GPX or FIT files with “Import…”.");
    box.hidden = true;
    shownTracks.hidden = true;
    tracksPerYear.hidden = true;
    controls.hidden = true; // nothing to filter
    timeControls.hidden = true;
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

  // No track matches: said on the map itself, with a way back to all tracks.
  const resetButton = el("button", { type: "button" }, t("Show all tracks"));
  resetButton.addEventListener("click", () => {
    for (const [name, s] of filterSelects) { filters[name] = ""; s.value = ""; }
    stopPlay();
    fromInput.value = "0"; toInput.value = String(Math.max(0, months.length - 1)); setTime();
    redraw(true);
  });
  const empty = el("div", { class: "map-message", hidden: true },
    el("p", {}, t("No track matches these filters.")), resetButton);

  function redraw(fit) {
    const ids = new Set(records.filter(matches).map((r) => r.id));
    // Kept in place, so the controls do not jump; heat maps have no colours.
    colourSelect.querySelector("select").disabled = mode === "heat";
    colourSelect.classList.toggle("muted", mode === "heat");
    if (!module) return;
    empty.hidden = ids.size > 0;
    const colourOf = (id) => colourValue(COLOUR_OF[filters.colour](byId.get(id), years));
    const dashedOf = (id) => byId.get(id).kind.value === "planned";
    const drawn = module.drawAllTracks(ids, mode, colourOf, dashedOf, (id) => (hideEnds ? endCut_m(id) : 0), fit);
    const tooShort = ids.size - drawn.size;
    legend.replaceChildren(...(mode === "heat" ? heatLegend(module.heatRamp())
      : legendFor(filters.colour, records.filter((r) => drawn.has(r.id)), years)));
    fillList(drawn);
    const shownRecords = records.filter((r) => drawn.has(r.id));
    yearTitle.textContent = t("Tracks per year ({n} shown)", { n: shownRecords.length });
    yearTable.replaceChildren(perYear(shownRecords, items));
    const parts = [t("{n} of {total} tracks shown", { n: drawn.size, total: records.length })];
    if (timeSet()) {
      parts.push(t("{from} to {to}", { from: fromText.textContent, to: toText.textContent }));
      const undated = records.filter((r) => !month(r)).length;
      if (undated) parts.push(t("{k} without a date not shown", { k: undated }));
    }
    if (tooShort) {
      parts.push(t("{k} too short to draw without start and end", { k: tooShort }));
    }
    count.textContent = parts.join(" · ");
    note.textContent = (mode === "heat"
      ? t("The colour shows how many of the shown tracks pass a place: every {m} m along each track counts once.", { m: spacing })
      : t("Each line is one track; planned routes are dashed."));
  }

  count.textContent = t("Loading…");
  const key = keyOf(records);
  // Back from a track: the map where it was (its camera is read before the
  // old map is replaced).
  const camera = cache?.key === key && cache.module ? cache.module.allMapCamera() : null;
  if (cache?.key !== key) {
    const lines = fetch("/map/tracks").then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))));
    cache = { key, lines, module: null };
    lines.catch(() => { if (cache?.lines === lines) cache = null; }); // tried again next time
  }
  const entry = cache;
  Promise.all([mapModule, entry.lines])
    .then(async ([m, lines]) => {
      const shown = await m.showAllTracks(box, note, lines,
        (id) => (items.has(id) ? describe(items.get(id)) : { name: `#${id}`, detail: "" }),
        (id) => { location.hash = `#/track/${id}/map`; }, camera);
      if (!shown) { count.textContent = ""; return; }
      shown.map.getContainer().append(empty);
      module = m;
      entry.module = m;
      spacing = lines.spacing_m;
      years.ramp = (await m.mapIsDark()) ? YEAR_RAMP.dark : YEAR_RAMP.light;
      const { present, parts } = await m.allTracksBasemap();
      basemap.replaceChildren(...parts, ...(present ? [] : [" ", basemapButton(m, view)]));
      redraw(!camera);
    })
    .catch((e) => { count.textContent = ""; mapFailed(note, e); });
}

// The offline basemap from the page (Phase 21.5, ADR-050): what
// `alpha get-map --yes` does, after a confirmation that says what is
// covered and who learns what. Nothing is contacted before the OK.
function basemapButton(m, view) {
  const button = el("button", { type: "button" }, t("Download the offline map…"));
  const status = el("span", { class: "muted", role: "status" });
  button.addEventListener("click", async () => {
    status.textContent = "";
    let plan;
    try { plan = await api("/map/basemap/plan"); } catch (e) { status.textContent = e.message; return; }
    if (!plan.track_count) { status.textContent = t("No tracks yet: import GPX or FIT files with “Import…”."); return; }
    const areas = plan.area_count === 1 ? t("one area") : t("{k} areas", { k: plan.area_count });
    const tracks = plan.track_count === 1 ? t("one track") : t("the {k} tracks", { k: plan.track_count });
    const ok = confirm(t("Download the offline map from Protomaps?") + "\n\n"
      + t("It covers {areas} around {tracks} of all profiles ({km} km around each, "
        + "zoom levels up to {z}). The servers ({hosts}) learn which map tiles are read: areas of about "
        + "10 × 7 km around your tracks, never the tracks. ALPHA reads the size first and downloads nothing "
        + "above {mb} MB; a large map can take some minutes.",
      { areas, tracks, km: num(plan.margin_km, 1, 0), z: plan.max_zoom,
        hosts: plan.hosts.join(", "), mb: num(plan.max_mb, 0) }));
    if (!ok) return;
    button.disabled = true;
    status.textContent = t("Downloading the offline map… this can take some minutes.");
    try {
      const r = await api("/map/basemap", { method: "POST" });
      if (!r.downloaded) {
        status.textContent = t("Not downloaded: the map would be {size} MB, more than {mb} MB. In a terminal, "
          + "'alpha get-map' with a smaller --margin-km or --max-zoom gets a smaller one.",
        { size: num(r.size_mb, 1), mb: num(r.max_mb, 0) });
        button.disabled = false;
        return;
      }
      m.forgetMapInfo();
      renderAllMap(view); // the map again, now on the downloaded basemap
    } catch (e) {
      status.textContent = e.message;
      button.disabled = false;
    }
  });
  return el("span", { class: "basemap-get" }, button, " ", status);
}
