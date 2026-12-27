// Offline map for the local page (Phase 9, ADR-022).
//
// Everything is served by ALPHA itself: MapLibre, the PMTiles reader, the
// basemap style, fonts and icons (vendor/), the basemap file (/map/...),
// the relief tiles built from stored elevation tiles (/map/relief/..., Phase
// 18.4), and the track coordinates (/tracks/{id}/geometry). Nothing is loaded from
// the internet. Server data reaches the page only as numbers and as text
// through textContent; no HTML is built from it.

import * as maplibregl from "./vendor/maplibre-gl/maplibre-gl.mjs";
import { currentLanguage, t } from "./js/i18n.js";
import { shownBbox, withoutEnds } from "./js/lines.js";

const { pmtiles, basemaps } = window; // classic scripts loaded before this module

// The {fontstack} and {range} tokens must stay literal: new URL() would
// percent-encode the braces, so only the folder goes through it.
const GLYPHS = new URL("./vendor/basemaps-assets/fonts/", import.meta.url).href + "{fontstack}/{range}.pbf";
const SPRITE = new URL("./vendor/basemaps-assets/sprites/v4/light", import.meta.url).href;
const BASEMAP = new URL("/map/basemap.pmtiles", location.href).href;

let info = null; // GET /map/info
let protocolAdded = false;
let reliefInfo = null; // GET /map/relief
const RELIEF_KEY = "alpha.relief"; // "on" when the user switched the relief on
// The braces must stay literal (new URL() would encode them).
const RELIEF_TILES = location.origin + "/map/relief/{z}/{x}/{y}.png";

async function relief() {
  if (reliefInfo === null) {
    const response = await fetch("/map/relief");
    reliefInfo = response.ok ? await response.json() : { dataset: null, stored: [], attribution: "", minzoom: 0, maxzoom: 0 };
  }
  return reliefInfo;
}

const reliefOn = () => { try { return localStorage.getItem(RELIEF_KEY) === "on"; } catch { return false; } };

// Shaded relief (Phase 18.4, ADR-044): a hillshade layer below the labels,
// off by default; a button on the map switches it. Without stored elevation
// tiles the button is greyed out and says why.
let reliefCount = 0;
function addRelief(map, r) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "relief-toggle";
  button.textContent = t("Relief");
  const container = document.createElement("div");
  container.className = "maplibregl-ctrl maplibregl-ctrl-group";
  container.append(button);
  map.addControl({ onAdd: () => container, onRemove: () => container.remove() }, "top-left");
  if (!r.dataset) {
    // Focusable and said to be unavailable; a press shows why (a title is
    // never seen on a touch screen or by most keyboard users).
    button.setAttribute("aria-disabled", "true");
    const why = document.createElement("p");
    why.className = "relief-why";
    why.id = `relief-why-${++reliefCount}`;
    why.hidden = true;
    why.textContent = t("No relief yet: it is drawn from stored elevation tiles. Check the elevation of a track "
      + "with COP30 (or add local DGM1 tiles) and the relief appears around it.");
    button.setAttribute("aria-describedby", why.id);
    button.setAttribute("aria-expanded", "false");
    button.addEventListener("click", () => {
      why.hidden = !why.hidden;
      button.setAttribute("aria-expanded", String(!why.hidden));
    });
    container.append(why);
    return;
  }
  map.addSource("relief", { type: "raster-dem", tiles: [RELIEF_TILES], tileSize: 256, encoding: "mapbox",
    minzoom: r.minzoom, maxzoom: r.maxzoom, attribution: r.attribution });
  const labels = map.getStyle().layers.find((l) => l.type === "symbol")?.id;
  map.addLayer({ id: "relief", type: "hillshade", source: "relief",
    layout: { visibility: reliefOn() ? "visible" : "none" },
    paint: { "hillshade-exaggeration": 0.35, "hillshade-shadow-color": "#3d3a35" } }, labels);
  const show = (on) => {
    map.setLayoutProperty("relief", "visibility", on ? "visible" : "none");
    button.setAttribute("aria-pressed", String(on));
    try { localStorage.setItem(RELIEF_KEY, on ? "on" : "off"); } catch { /* private mode: not kept */ }
  };
  button.setAttribute("aria-pressed", String(reliefOn()));
  button.title = t("Shaded relief from your stored elevation tiles ({datasets}), from zoom level {z}; "
    + "nothing is downloaded.", { datasets: r.dataset, z: r.minzoom });
  button.addEventListener("click", () => show(button.getAttribute("aria-pressed") !== "true"));
}

async function mapInfo() {
  if (info === null) {
    const response = await fetch("/map/info");
    info = response.ok ? await response.json() : { basemap: false, attribution: "" };
  }
  return info;
}

async function style() {
  const i = await mapInfo();
  const background = getComputedStyle(document.body).getPropertyValue("--bg").trim() || "#f7f7f5";
  if (!i.basemap) {
    return { version: 8, glyphs: GLYPHS, sources: {}, layers: [{ id: "bg", type: "background", paint: { "background-color": background } }] };
  }
  if (!protocolAdded) {
    maplibregl.addProtocol("pmtiles", new pmtiles.Protocol().tile);
    protocolAdded = true;
  }
  return {
    version: 8,
    glyphs: GLYPHS,
    sprite: SPRITE,
    sources: {
      protomaps: { type: "vector", url: `pmtiles://${BASEMAP}`, attribution: i.attribution },
    },
    layers: basemaps.layers("protomaps", basemaps.namedFlavor("light"), { lang: currentLanguage() }),
  };
}

const css = (name) => getComputedStyle(document.body).getPropertyValue(name).trim();

// Gradient bands exactly as in the profile strip (index.html BANDS).
const BAND_LIMITS = [[5, "--g0"], [15, "--g1"], [25, "--g2"], [40, "--g3"], [60, "--g4"], [Infinity, "--g5"]];
function bandColor(gradient) {
  if (gradient == null) return css("--line");
  return css(BAND_LIMITS.find(([hi]) => Math.abs(gradient) < hi)[1]);
}

// One line feature per run of vertices whose bin has the same colour.
// colorOf(bin) returns a colour; bins are profile bins or path bins (both
// on the profile axis, ADR-022, ADR-025). widthOf(bin), if given, sets the
// line's width there (Phase 24.3).
function coloured(geometry, bins, colorOf, widthOf = null) {
  const features = [];
  const binAt = (d) => {
    let lo = 0, hi = bins.length - 1;
    while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (bins[mid].start_distance_m <= d) lo = mid; else hi = mid - 1; }
    return bins[lo];
  };
  for (const part of geometry.parts) {
    let run = null;
    for (let k = 1; k < part.lat_deg.length; k++) {
      const mid = (part.distance_m[k - 1] + part.distance_m[k]) / 2;
      const bin = bins.length ? binAt(mid) : null;
      const color = bin ? colorOf(bin) : css("--accent");
      const width = bin && widthOf ? widthOf(bin) : 4;
      const a = [part.lon_deg[k - 1], part.lat_deg[k - 1]], b = [part.lon_deg[k], part.lat_deg[k]];
      if (run && run.properties.color === color && run.properties.width === width) run.geometry.coordinates.push(b);
      else { run = { type: "Feature", properties: { color, width }, geometry: { type: "LineString", coordinates: [a, b] } }; features.push(run); }
    }
  }
  return { type: "FeatureCollection", features };
}

function lineOf(geometry, color) {
  return {
    type: "FeatureCollection",
    features: geometry.parts.map((p) => ({
      type: "Feature", properties: { color },
      geometry: { type: "LineString", coordinates: p.lon_deg.map((lon, i) => [lon, p.lat_deg[i]]) },
    })),
  };
}

// Position at a distance along the track (linear between kept vertices).
function positionAt(geometry, d) {
  for (const p of geometry.parts) {
    const ds = p.distance_m;
    if (!ds.length || d < ds[0] || d > ds[ds.length - 1]) continue;
    let k = 1;
    while (k < ds.length - 1 && ds[k] < d) k++;
    const span = ds[k] - ds[k - 1], f = span > 0 ? (d - ds[k - 1]) / span : 0;
    return [p.lon_deg[k - 1] + f * (p.lon_deg[k] - p.lon_deg[k - 1]), p.lat_deg[k - 1] + f * (p.lat_deg[k] - p.lat_deg[k - 1])];
  }
  return null;
}

function nearestDistance(geometry, lngLat) {
  let best = null, bestD = Infinity;
  const cos = Math.cos((lngLat.lat * Math.PI) / 180);
  for (const p of geometry.parts) {
    for (let i = 0; i < p.lat_deg.length; i++) {
      const dx = (p.lon_deg[i] - lngLat.lng) * cos, dy = p.lat_deg[i] - lngLat.lat;
      const dd = dx * dx + dy * dy;
      if (dd < bestD) { bestD = dd; best = p.distance_m[i]; }
    }
  }
  return best;
}

// The map's own control labels in the page language (16.1).
function mapLocale() {
  return {
    "NavigationControl.ZoomIn": t("Zoom in"), "NavigationControl.ZoomOut": t("Zoom out"),
    "NavigationControl.ResetBearing": t("Drag to rotate map, click to reset north"),
    "AttributionControl.ToggleAttribution": t("Toggle attribution"),
    "AttributionControl.MapFeedback": t("Map feedback"),
    "Map.Title": t("Map"), "Marker.Title": t("Map marker"),
    "CooperativeGesturesHandler.MobileHelpText": t("Use two fingers to move the map"),
    "CooperativeGesturesHandler.WindowsHelpText": t("Use Ctrl + scroll to zoom the map"),
    "CooperativeGesturesHandler.MacHelpText": t("Use ⌘ + scroll to zoom the map"),
  };
}

// camera: { center, zoom } to start from instead of the geometry's box.
async function createMap(container, note, geometry, camera = null) {
  container.replaceChildren();
  const map = new maplibregl.Map({
    container, style: await style(), attributionControl: { compact: true }, locale: mapLocale(),
    ...(camera || { bounds: geometry.bbox_deg, fitBoundsOptions: { padding: 30 } }),
    // 21.4: on a touch screen one finger scrolls the page, two move the map.
    cooperativeGestures: matchMedia("(pointer: coarse)").matches,
  });
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }));
  map.addControl(new maplibregl.ScaleControl({ unit: "metric" }));
  // An invalid style never fires "load": report it instead of waiting forever.
  await new Promise((resolve, reject) => {
    map.once("load", resolve);
    map.once("error", (e) => { if (!map.loaded()) reject(e.error || e); });
  }).catch((e) => { note.textContent = t("Map error: ") + (e.message || e); throw e; });
  addRelief(map, await relief());
  return map;
}

function addLine(map, id, data, width) {
  map.addSource(id, { type: "geojson", data });
  map.addLayer({ id, type: "line", source: id, layout: { "line-cap": "round", "line-join": "round" },
    paint: { "line-color": ["get", "color"], "line-width": ["coalesce", ["get", "width"], width] } });
}

// Start (filled) and end (ring) of each track, so a walk begun elsewhere on
// a loop shows (Phase 16.1). Circles only: a plain background has no fonts.
function addEnds(map, tracks) {
  const features = [];
  for (const [geometry, color] of tracks) {
    const first = geometry.parts[0], last = geometry.parts[geometry.parts.length - 1];
    if (!first?.lat_deg.length || !last?.lat_deg.length) continue;
    const point = (p, i, end) => ({ type: "Feature", properties: { color, end },
      geometry: { type: "Point", coordinates: [p.lon_deg[i], p.lat_deg[i]] } });
    features.push(point(first, 0, false), point(last, last.lat_deg.length - 1, true));
  }
  map.addSource("ends", { type: "geojson", data: { type: "FeatureCollection", features } });
  // The end is a larger hollow ring, so on a loop the start dot shows inside it.
  map.addLayer({ id: "ends", type: "circle", source: "ends", paint: {
    "circle-radius": ["case", ["get", "end"], 11, 6], "circle-stroke-width": ["case", ["get", "end"], 3, 2],
    "circle-stroke-color": ["case", ["get", "end"], ["get", "color"], css("--panel")],
    "circle-color": ["case", ["get", "end"], "rgba(0, 0, 0, 0)", ["get", "color"]] } });
}

let current = null; // { map, geometry, marker, note }
const GRADIENT_NOTE = () => t("Track coloured by gradient, as in the profile below.");

// The track of the detail view, coloured like the profile strip. onHover(d)
// is called with the distance under the pointer, or null.
export async function showTrack(container, note, trackId, bins, onHover) {
  current?.map.remove();
  current = null;
  const response = await fetch(`/tracks/${trackId}/geometry`);
  if (!response.ok) { note.textContent = t("Map: the track geometry could not be loaded."); return; }
  const geometry = await response.json();
  if (!geometry.bbox_deg) { note.textContent = t("Map: this track has no points."); return; }
  const map = await createMap(container, note, geometry);
  addLine(map, "track", coloured(geometry, bins, (b) => bandColor(b.gradient_percent)), 4);
  const marker = new maplibregl.Marker({ color: css("--accent") });
  current = { map, geometry, marker, note, bins };
  map.on("mousemove", "track", (e) => onHover(nearestDistance(geometry, e.lngLat)));
  map.on("mouseleave", "track", () => onHover(null));
  map.on("mouseenter", "track", () => { map.getCanvas().style.cursor = "crosshair"; });
  note.textContent = GRADIENT_NOTE() + (await basemapNote());
}

async function basemapNote() {
  return (await mapInfo()).basemap
    ? " " + t("Map: offline file.")
    : " " + t("No offline basemap yet: the background is plain. The Map view downloads one for the areas "
      + "around your tracks (or 'alpha get-map --yes' in a terminal).");
}

// Recolour the current track. bins = null goes back to the gradient of the
// profile bins; otherwise varOf(bin) names a CSS colour token of the page
// (e.g. "--p-path"), and text replaces the note; widthOf(bin) optionally
// sets the width. Returns false without a map.
export async function colourTrack(bins, varOf, text, widthOf = null) {
  if (!current) return false;
  const data = bins
    ? coloured(current.geometry, bins, (b) => css(varOf(b)), widthOf)
    : coloured(current.geometry, current.bins, (b) => bandColor(b.gradient_percent));
  current.map.getSource("track").setData(data);
  current.note.textContent = (bins ? text : GRADIENT_NOTE()) + (await basemapNote());
  return true;
}

// Marker at a distance along the current track (from the profile), or hidden.
export function setMarker(d) {
  if (!current) return;
  const at = d == null ? null : positionAt(current.geometry, d);
  if (at) current.marker.setLngLat(at).addTo(current.map); else current.marker.remove();
}

// A stretch of the current track (from the profile, Phase 20.2), drawn wide
// under the track; from = null clears it.
export function showStretch(from, to) {
  if (!current) return;
  const features = [];
  for (const p of from == null ? [] : current.geometry.parts) {
    const ds = p.distance_m;
    if (!ds.length || ds[ds.length - 1] <= from || ds[0] >= to) continue;
    const coords = [];
    const lo = Math.max(from, ds[0]), hi = Math.min(to, ds[ds.length - 1]);
    const at = (d) => {
      let k = 1;
      while (k < ds.length - 1 && ds[k] < d) k++;
      const span = ds[k] - ds[k - 1], f = span > 0 ? (d - ds[k - 1]) / span : 0;
      return [p.lon_deg[k - 1] + f * (p.lon_deg[k] - p.lon_deg[k - 1]), p.lat_deg[k - 1] + f * (p.lat_deg[k] - p.lat_deg[k - 1])];
    };
    coords.push(at(lo));
    for (let i = 0; i < ds.length; i++) if (ds[i] > lo && ds[i] < hi) coords.push([p.lon_deg[i], p.lat_deg[i]]);
    coords.push(at(hi));
    features.push({ type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: coords } });
  }
  const data = { type: "FeatureCollection", features };
  const map = current.map;
  if (map.getSource("stretch")) { map.getSource("stretch").setData(data); return; }
  map.addSource("stretch", { type: "geojson", data });
  map.addLayer({ id: "stretch", type: "line", source: "stretch", layout: { "line-cap": "round", "line-join": "round" },
    paint: { "line-color": css("--accent"), "line-width": 12, "line-opacity": 0.35 } }, "track");
}

// Is the current map's background dark? The offline basemap is always the
// light one; without it the background is the page's own (Phase 24.3).
export async function mapIsDark() {
  if ((await mapInfo()).basemap) return false;
  const hex = css("--bg").replace("#", "");
  if (hex.length !== 6) return false;
  const [r, g, b] = [0, 2, 4].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.4;
}

// Full-hour marks along the current track (Phase 24.3): marks are
// { distance, text, kind } with kind "estimated" or "recorded"; colours are
// CSS tokens of the page ("--mark-est", "--mark-rec", or their dark twins).
// An empty list clears them.
export async function showHourMarks(marks) {
  if (!current) return;
  const dark = await mapIsDark();
  const colour = (kind) => css((dark ? "--mark-dark-" : "--mark-") + (kind === "recorded" ? "rec" : "est"));
  const features = marks.map((m) => [m, positionAt(current.geometry, m.distance)]).filter(([, at]) => at)
    .map(([m, at]) => ({ type: "Feature", properties: { text: m.text, color: colour(m.kind), below: m.kind === "recorded" },
      geometry: { type: "Point", coordinates: at } }));
  const data = { type: "FeatureCollection", features };
  const map = current.map;
  if (map.getSource("hours")) { map.getSource("hours").setData(data); return; }
  map.addSource("hours", { type: "geojson", data });
  map.addLayer({ id: "hours", type: "circle", source: "hours", paint: {
    "circle-radius": 6, "circle-color": ["get", "color"], "circle-stroke-width": 2, "circle-stroke-color": css("--panel") } });
  map.addLayer({ id: "hours-text", type: "symbol", source: "hours", layout: {
    "text-field": ["get", "text"], "text-font": ["Noto Sans Medium"], "text-size": 12,
    "text-anchor": ["case", ["get", "below"], "top", "bottom"],
    "text-offset": ["case", ["get", "below"], ["literal", [0, 0.8]], ["literal", [0, -0.8]]] },
    paint: { "text-color": dark ? "#e8e8e3" : "#1d1d1b", "text-halo-color": dark ? "#16171a" : "#ffffff", "text-halo-width": 1.5 } });
}

// A comparison: plan (A) and activity (B) together.
export async function showComparison(container, note, a, b) {
  const [ga, gb] = await Promise.all([a, b].map(async (id) => {
    const r = await fetch(`/tracks/${id}/geometry`);
    return r.ok ? r.json() : null;
  }));
  if (!ga?.bbox_deg || !gb?.bbox_deg) { note.textContent = t("Map: a track geometry could not be loaded."); return; }
  const bbox = [Math.min(ga.bbox_deg[0], gb.bbox_deg[0]), Math.min(ga.bbox_deg[1], gb.bbox_deg[1]),
    Math.max(ga.bbox_deg[2], gb.bbox_deg[2]), Math.max(ga.bbox_deg[3], gb.bbox_deg[3])];
  const map = await createMap(container, note, { bbox_deg: bbox });
  addLine(map, "a", lineOf(ga, css("--muted")), 6);
  addLine(map, "b", lineOf(gb, css("--accent")), 3);
  addEnds(map, [[ga, css("--muted")], [gb, css("--accent")]]);
  note.textContent = t("Grey: A (#{a}); blue: B (#{b}).", { a, b }) + " "
    + t("Filled circle: start; ring: end.");
}

// --- All hikes on one map (Phase 21.2, ADR-049) --------------------------------
//
// The lines come from GET /map/tracks: points every spacing_m metres along
// each track. The page only chooses which tracks to draw and how; it
// computes no distance. Hiding the ends leaves out whole points: with even
// spacing, n points are n × spacing_m metres along the way.

let all = null; // { map, lines, note }

const ALL_SOURCES = ["all-lines", "all-heat"];
const LINE_LAYERS = ["all-lines", "all-dashed"]; // tracks, planned routes (dashed)

// The heat map's colours by density, from one track to many (a viridis-like
// ramp: ordered in lightness, readable with the common colour-vision
// deficiencies). The first stop is already visible, so one track shows; on
// a dark page the ramp starts lighter, so it still rises in contrast.
export function heatRamp() {
  const dark = parseInt(css("--bg").slice(1, 3), 16) < 128;
  return dark
    ? [[0, "rgba(110, 100, 190, 0)"], [0.02, "rgba(110, 100, 190, 0.7)"], [0.15, "rgb(70, 130, 200)"],
      [0.35, "rgb(40, 170, 160)"], [0.65, "rgb(120, 210, 100)"], [1, "rgb(253, 231, 37)"]]
    : [[0, "rgba(68, 1, 84, 0)"], [0.02, "rgba(68, 1, 84, 0.6)"], [0.15, "rgb(59, 82, 139)"],
      [0.35, "rgb(33, 145, 140)"], [0.65, "rgb(94, 201, 98)"], [1, "rgb(253, 231, 37)"]];
}
const NEAR_PX = 8; // a pointer this close to a line is on it (thin lines, fingers)
const LIST_MAX = 6; // tracks named in one popup

// The ids of the drawn tracks within NEAR_PX of a screen point, nearest
// layer order first, each once.
function tracksAt(map, point) {
  const box = [[point.x - NEAR_PX, point.y - NEAR_PX], [point.x + NEAR_PX, point.y + NEAR_PX]];
  const ids = [];
  for (const f of map.queryRenderedFeatures(box, { layers: LINE_LAYERS })) {
    if (!ids.includes(f.properties.id)) ids.push(f.properties.id);
  }
  return ids;
}

// A popup's content: one entry per track ("#4 Name" and "date · km · ↑ m"),
// as links when asked. Built from nodes; every text goes in as textContent.
function trackList(ids, describe, links) {
  const list = document.createElement("ul");
  list.className = "map-track-list";
  for (const id of ids.slice(0, LIST_MAX)) {
    const { name, detail } = describe(id);
    const item = document.createElement("li");
    const title = document.createElement(links ? "a" : "strong");
    if (links) title.href = `#/track/${id}/map`;
    title.textContent = name;
    const line = document.createElement("span");
    line.textContent = detail;
    item.append(title, document.createElement("br"), line);
    list.append(item);
  }
  if (ids.length > LIST_MAX) {
    const more = document.createElement("li");
    more.textContent = t("and {n} more tracks here", { n: ids.length - LIST_MAX });
    list.append(more);
  }
  return list;
}

// Draw the lines of every track as a map (Phase 21.2). describe(id) gives
// { name, detail } for the popups; onOpen(id) opens a track; camera (from
// allMapCamera) starts where an earlier map was. A mouse on a
// line names every track under it; a click on a single track opens it. A tap
// (no hover on touch screens), or a click where tracks overlap, shows them as
// links first (UX review 21.4).
export async function showAllTracks(container, note, lines, describe, onOpen, camera = null) {
  all?.map.remove();
  all = null;
  if (!lines.bbox_deg) { note.textContent = t("No tracks to draw yet."); return null; }
  const map = await createMap(container, note, lines, camera);
  for (const id of ALL_SOURCES) map.addSource(id, { type: "geojson", data: { type: "FeatureCollection", features: [] } });
  // Points lie every spacing_m along each track. Zoomed out, one zoom level
  // doubles the points under the 7 px radius, so the intensity halves per
  // level: one track stays faint and many overlapping tracks bright at every
  // zoom (about a fifth of the ramp for one track). Zoomed in, from where
  // the points lie about half a radius apart (zoom 13 at 25 m), the radius
  // doubles per level instead, so a track stays a band and not a row of
  // dots; the points under it, and the intensity, stay.
  const spacing = lines.spacing_m;
  const near = Math.min(22, Math.max(1, 13 + Math.log2(25 / spacing)));
  const intensity = (zoom) => 0.08 * (spacing / 25) * 2 ** (zoom - 13);
  map.addLayer({ id: "all-heat", type: "heatmap", source: "all-heat", maxzoom: 18, layout: { visibility: "none" },
    paint: {
      "heatmap-radius": ["interpolate", ["exponential", 2], ["zoom"], 0, 7, near, 7, near + 4, 7 * 16],
      "heatmap-intensity": ["interpolate", ["exponential", 2], ["zoom"], 0, intensity(0), near, intensity(near), 24, intensity(near)],
      "heatmap-color": ["interpolate", ["linear"], ["heatmap-density"], ...heatRamp().flat()],
      "heatmap-opacity": 0.85,
    } });
  const lineLayer = (id, dashed, extra) => map.addLayer({ id, type: "line", source: "all-lines",
    filter: dashed ? ["==", ["get", "dashed"], true] : ["!=", ["get", "dashed"], true],
    layout: { "line-cap": dashed ? "butt" : "round", "line-join": "round" },
    paint: { "line-color": ["get", "color"], "line-width": 2.5, "line-opacity": 0.75, ...extra } });
  lineLayer("all-lines", false, {});
  lineLayer("all-dashed", true, { "line-dasharray": [2, 1.5] });
  map.addLayer({ id: "all-hover", type: "line", source: "all-lines", filter: ["in", ["get", "id"], ["literal", []]],
    layout: { "line-cap": "round", "line-join": "round" },
    paint: { "line-color": ["get", "color"], "line-width": 6 } });
  const hover = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 10, className: "map-tracks" });
  const pinned = new maplibregl.Popup({ closeButton: true, closeOnClick: true, offset: 10, className: "map-tracks" });
  const highlight = (ids) => map.setFilter("all-hover", ["in", ["get", "id"], ["literal", ids]]);
  map.on("mousemove", (e) => {
    if (pinned.isOpen()) return;
    const ids = tracksAt(map, e.point);
    map.getCanvas().style.cursor = ids.length ? "pointer" : "";
    highlight(ids);
    if (ids.length) hover.setLngLat(e.lngLat).setDOMContent(trackList(ids, describe, false)).addTo(map);
    else hover.remove();
  });
  map.getCanvas().addEventListener("mouseleave", () => { if (!pinned.isOpen()) { hover.remove(); highlight([]); } });
  map.on("click", (e) => {
    const ids = tracksAt(map, e.point);
    if (!ids.length) return;
    const touch = e.originalEvent?.pointerType === "touch";
    if (ids.length === 1 && !touch) { onOpen(ids[0]); return; }
    hover.remove();
    highlight(ids);
    pinned.setLngLat(e.lngLat).setDOMContent(trackList(ids, describe, true)).addTo(map);
  });
  pinned.on("close", () => highlight([]));
  all = { map, lines, note, highlight };
  return all;
}

// Where the map of all tracks looks (centre, zoom), to return there later.
export function allMapCamera() {
  if (!all) return null;
  return { center: all.map.getCenter(), zoom: all.map.getZoom() };
}

// Highlight one track's line (from the list under the map), or none.
export function highlightTrack(id) {
  all?.highlight(id == null ? [] : [id]);
}

// Redraw: ids = the tracks to show (a Set), mode "lines" or "heat",
// colourOf(id) a colour for lines, dashedOf(id) true for a dashed line (a
// planned route), cutOf(id) = metres to leave out at both
// ends (0 = none). fit: move the map to the shown tracks. Returns the ids
// of the tracks drawn (a track too short to show without its ends is not).
export function drawAllTracks(ids, mode, colourOf, dashedOf, cutOf, fit) {
  if (!all) return new Set();
  const { map, lines } = all;
  const lineFeatures = [], points = [];
  const drawn = new Set();
  for (const track of lines.tracks) {
    if (!ids.has(track.id)) continue;
    const parts = withoutEnds(track.parts, Math.round(cutOf(track.id) / lines.spacing_m));
    if (!parts) continue;
    drawn.add(track.id);
    const color = colourOf(track.id), dashed = dashedOf(track.id);
    for (const p of parts) {
      const coordinates = p.lon_deg.map((lon, i) => [lon, p.lat_deg[i]]);
      if (coordinates.length > 1) {
        lineFeatures.push({ type: "Feature", properties: { id: track.id, color, dashed }, geometry: { type: "LineString", coordinates } });
      }
      for (const c of coordinates) points.push({ type: "Feature", properties: {}, geometry: { type: "Point", coordinates: c } });
    }
  }
  map.getSource("all-lines").setData({ type: "FeatureCollection", features: lineFeatures });
  map.getSource("all-heat").setData({ type: "FeatureCollection", features: points });
  map.setLayoutProperty("all-heat", "visibility", mode === "heat" ? "visible" : "none");
  // In heat-map mode the lines stay as invisible hit targets for hover and
  // click. Many lines are drawn lighter, so where they cross stays readable.
  const opacity = Math.min(0.9, Math.max(0.4, 0.9 - 0.1 * Math.log2(Math.max(drawn.size, 1) / 5)));
  for (const layer of LINE_LAYERS) {
    map.setPaintProperty(layer, "line-opacity", mode === "heat" ? 0 : opacity);
    map.setPaintProperty(layer, "line-width", mode === "heat" ? 8 : 2.5);
  }
  // The highlight in a heat map is neutral: the line colours are not shown.
  map.setPaintProperty("all-hover", "line-color", mode === "heat" ? css("--text") : ["get", "color"]);
  if (fit) {
    const bbox = shownBbox(lines, ids);
    if (bbox) map.fitBounds(bbox, { padding: 30, maxZoom: 14, duration: 0 });
  }
  return drawn;
}

// The basemap's state for the Map view: { present, parts } with parts a
// paragraph's content, the command as code kept on one line.
export async function allTracksBasemap() {
  if ((await mapInfo()).basemap) return { present: true, parts: [t("Map: offline file.")] };
  const template = t("No offline basemap yet: the background is plain. “Download the offline map…” gets one "
    + "for the areas around your tracks (or {download} in a terminal).");
  const commands = { download: "alpha get-map --yes" };
  const parts = template.split(/\{(\w+)\}/).map((piece, i) => {
    if (i % 2 === 0) return piece;
    const code = document.createElement("code");
    code.className = "nowrap";
    code.textContent = commands[piece] ?? piece;
    return code;
  });
  return { present: false, parts };
}

// After a download: the next map asks again whether there is a basemap.
export function forgetMapInfo() {
  info = null;
}
