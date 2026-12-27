"""Pacing (Phase 15.2, ADR-033); pace along the way (Phase 24.1, ADR-054)."""

from typing import Any

from alpha.application.pacing import PacingView
from alpha.domain.pacing import (
    LAST_TO_FIRST_CHANCE,
    PACE_ALONG_CHANCE,
    PACE_WINDOW_M,
    PaceAlong,
)
from alpha.report.common import (
    REPORT_FORMAT_VERSION,
    _round,
    elevation_series_report,
    stored_track_ref,
)

# --- pacing (Phase 15.2, ADR-033) ----------------------------------------------

PACING_NOTES = (
    "Pacing is calculated from your recording: moving time for every 50 m of "
    "the way, with stops and recording gaps counted apart as not moving.",
    "The speed factor of a part is the time a standard hiker (DIN 33466) needs "
    "for its distance, ascent, and descent, divided by your moving time there: "
    "above 1 is faster than the standard hiker. Last against first compares "
    "the two for their terrain; it does not say why one was slower "
    "(tiredness, path surface, weather, or a short stop not recognised as one "
    "all look the same).",
    "On generated hikes without any slowdown, last against first ranged from "
    "about 0.82 to 1.07 in three parts: a single hike in that range shows no "
    "difference ALPHA can tell apart from chance.",
    "Pace along the way is the speed factor over the 250 m around each 50 m "
    "of the way, against the speed factor of the whole hike. On generated "
    "hikes at one steady pace, 90 % of the way lay between 0.94 and 1.05 of "
    "the hike's own factor; outside that range the hike was slower or "
    "faster there for its terrain than it was on average.",
    "Very slow climbing on steep ground can fall below the moving threshold "
    "and count as not moving; such a stretch can then show as faster, and the "
    "rest of the hike as slower. The slow steps into and out of a stop do "
    "the same, so the way around a stop can show as faster. Each 50 m is "
    "measured on its own terrain, so these factors are not the parts' "
    "factors above; only their ratio to the hike's own is shown.",
)


def _along(a: PaceAlong | None) -> dict[str, Any] | None:
    if a is None:
        return None
    measured = a.window_m == PACE_WINDOW_M
    return {
        "window_m": a.window_m,
        "chance_range": list(PACE_ALONG_CHANCE) if measured else None,
        "walk_speed_factor": round(a.walk_factor, 3),
        "slower_m": round(a.distance_m("slower"), 1) if measured else None,
        "faster_m": round(a.distance_m("faster"), 1) if measured else None,
        "bins": [
            {
                "start_distance_m": round(s, 1),
                "end_distance_m": round(e, 1),
                "speed_factor": _round(f, 3),
                "ratio": _round(r, 3),
                "pace": pace,
            }
            for s, e, f, r, pace in zip(
                a.start_distance_m,
                a.end_distance_m,
                a.factors,
                a.ratios,
                a.paces,
                strict=True,
            )
        ],
        "runs": [
            {
                "pace": pace,
                "start_distance_m": round(s, 1),
                "end_distance_m": round(e, 1),
            }
            for pace, s, e in a.runs()
        ],
    }


def pacing_report(view: PacingView) -> dict[str, Any]:
    """Pace by gradient band and by part of an activity. Descriptive only."""
    r, p = view.record, view.pacing
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "track": stored_track_ref(r.id, r.source_filename, r.planned_track_id),
        "provenance": "calculated",
        "analysis": {
            "algorithm_version": view.analysis.algorithm_version,
            "params_hash": view.analysis.params_hash,
        },
        "elevation_series": elevation_series_report(view.dem),
        "params": {"parts": view.params.parts},
        "unknown_reason": view.unknown_reason,
        "moving_time_s": None if p is None else round(p.moving_s, 0),
        "bands": []
        if p is None
        else [
            {
                "band": b.band,
                "distance_m": round(b.distance_m, 1),
                "climb_m": _round(b.climb_m, 1),
                "moving_s": round(b.moving_s, 0),
                "not_moving_s": round(b.not_moving_s, 0),
                "speed_m_s": _round(b.speed_m_s, 3),
                "vertical_m_h": _round(b.vertical_m_h, 0),
            }
            for b in p.bands
        ],
        "parts": []
        if p is None
        else [
            {
                "index": x.index,
                "start_distance_m": round(x.start_distance_m, 1),
                "end_distance_m": round(x.end_distance_m, 1),
                "ascent_m": _round(x.ascent_m, 1),
                "descent_m": _round(x.descent_m, 1),
                "moving_s": round(x.moving_s, 0),
                "not_moving_s": round(x.not_moving_s, 0),
                "din_moving_s": _round(x.din_moving_s, 0),
                "speed_factor": _round(x.speed_factor, 3),
            }
            for x in p.parts
        ],
        "last_to_first": None if p is None else _round(p.last_to_first, 3),
        "last_to_first_beyond_chance": None
        if p is None
        else p.last_to_first_beyond_chance,
        "chance_range": list(LAST_TO_FIRST_CHANCE) if view.params.parts == 3 else None,
        "along": None if p is None else _along(p.along),
        "notes": list(PACING_NOTES),
    }
