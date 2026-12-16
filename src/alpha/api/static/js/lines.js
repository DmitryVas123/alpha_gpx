// Choosing what to draw of the lines of all tracks (Phase 21.2, ADR-049).
// Pure functions on GET /map/tracks, without the map, so a test can run them
// (tests/integration/test_geometry.py).

// The box around the tracks whose ids are in the Set ids, or null.
export function shownBbox(lines, ids) {
  let w = Infinity, s = Infinity, e = -Infinity, n = -Infinity;
  for (const track of lines.tracks) {
    if (!ids.has(track.id)) continue;
    for (const p of track.parts) {
      for (let i = 0; i < p.lat_deg.length; i++) {
        w = Math.min(w, p.lon_deg[i]); e = Math.max(e, p.lon_deg[i]);
        s = Math.min(s, p.lat_deg[i]); n = Math.max(n, p.lat_deg[i]);
      }
    }
  }
  return w === Infinity ? null : [w, s, e, n];
}

// The parts of a track without its first and last `cut` points (the ends of
// the whole track, not of each source segment). null when nothing is left.
export function withoutEnds(parts, cut) {
  if (!cut) return parts;
  const total = parts.reduce((sum, p) => sum + p.lat_deg.length, 0);
  if (total <= 2 * cut + 1) return null;
  let skip = cut;
  const out = [];
  for (const p of parts) {
    const n = p.lat_deg.length;
    const from = Math.min(skip, n);
    skip -= from;
    if (from < n) out.push({ lat_deg: p.lat_deg.slice(from), lon_deg: p.lon_deg.slice(from) });
  }
  let drop = cut;
  for (let k = out.length - 1; k >= 0 && drop > 0; k--) {
    const n = out[k].lat_deg.length, take = Math.min(drop, n);
    drop -= take;
    if (take === n) out.splice(k, 1);
    else out[k] = { lat_deg: out[k].lat_deg.slice(0, n - take), lon_deg: out[k].lon_deg.slice(0, n - take) };
  }
  return out;
}
