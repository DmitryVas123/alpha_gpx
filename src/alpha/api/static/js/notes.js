// Notes, warnings, and errors the server writes in English, shown in the page
// language (UX review F2, ADR-043).

import { num } from "./dom.js";
import { currentLanguage, t, templateKeys } from "./i18n.js";

const decimal = (v) => num(Number(v), String(v).split(".")[1]?.length || 0);

// Short names for warning and check codes (the message says the details).
export const ISSUE_LABELS = {
  KIND_GUESSED: "Kind guessed", KIND_INFERRED: "Kind guessed", ELEVATION_SOURCE_INFERRED: "Elevation source guessed",
  NO_TIMES: "No times", LIKELY_DUPLICATE: "Likely duplicate", MISSING_ELEVATION: "Missing elevation",
  MISSING_TIMESTAMPS: "Missing times", INSUFFICIENT_POINTS: "Too few points", INVALID_COORDINATE: "Invalid coordinates",
  NON_MONOTONIC_TIME: "Times out of order", ELEVATION_DRIFT: "Elevation drift", NO_TRACKS: "No tracks",
  RECORDING_GAP: "Recording gap", GPS_JUMP_DETECTED: "GPS jumps", ELEVATION_SPIKE_DETECTED: "Elevation spikes",
  DUPLICATE_POINTS: "Repeated points", SOURCE_SEGMENT_GAP: "Gap between parts", GRADIENT_OUTLIER: "Very steep bins",
};
export const issueLabel = (code) => t(ISSUE_LABELS[code] || code);

// Texts the server writes in English (ADR-043): a fixed text is a dictionary
// key; a text with values was made from a template (alpha.domain.text.msg) that
// is a key with {placeholders}. The longest literal template that matches wins,
// as in tests/server_texts.py. Numbers are shown in the page's format, other
// values translated when they are keys themselves, except a {name}: a name
// someone chose ("Ridge ascent") stays as typed. No match: English stays.
const literalLength = (key) => key.replace(/\{\w+\}/g, "").length;
const escape = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
let compiled = null;
const cache = new Map();

function patterns() {
  const language = currentLanguage();
  if (compiled?.language === language) return compiled.list;
  const list = templateKeys()
    .sort((a, b) => literalLength(b) - literalLength(a) || (a < b ? -1 : 1))
    .map((key) => {
      const names = [];
      const body = key.split(/\{(\w+)\}/).map((part, i) => {
        if (i % 2) { names.push(part); return "(.+?)"; }
        return escape(part);
      }).join("");
      return { key, names, re: new RegExp(`^${body}$`, "s") };
    });
  compiled = { language, list };
  cache.clear();
  return list;
}

function value(name, v) {
  if (/(^|_)id$/.test(name) || /^name\d*$/.test(name)) return v;
  if (/^-?\d+(\.\d+)?$/.test(v)) return decimal(v);
  return serverText(v);
}

export function serverText(text) {
  if (typeof text !== "string" || !text || currentLanguage() === "en") return text;
  const fixed = t(text);
  if (fixed !== text) return fixed;
  const list = patterns();
  if (cache.has(text)) return cache.get(text);
  let result = text;
  for (const { key, names, re } of list) {
    const m = re.exec(text);
    if (!m) continue;
    const vars = {};
    names.forEach((name, i) => { vars[name] = value(name, m[i + 1]); });
    result = t(key, vars);
    break;
  }
  cache.set(text, result);
  return result;
}

// The name the page has used since Phase 11.
export const noteText = serverText;
