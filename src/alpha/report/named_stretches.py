"""Named stretches (Phase 23.3, ADR-053): the stored stretches, and every
walk over one. Names, distances, elevations, and times; no coordinates."""

from typing import Any

from alpha.application.named_stretches import StretchWalk, StretchWalksView
from alpha.domain.named_stretch import MIN_PASSES_FOR_CHANCE, NAMED_STRETCH_CHANCE
from alpha.domain.pacing import along_positions
from alpha.persistence import NamedStretchRecord
from alpha.report.common import (
    REPORT_FORMAT_VERSION,
    _iso,
    _round,
    elevation_series_report,
)

WALKS_NOTES = (
    "A walk is listed when it passes the start of the stretch and then its "
    "end, within 100 m, and follows the stretch for at least 90 % of both, in "
    "the direction it was saved. A walk the other way is named under "
    "“Not included”; one that left the stretch for a detour or a shortcut is "
    "not listed. A walk over it twice is listed twice.",
    "Each walk is measured over its own part of the stretch, from and to the "
    "nearest 50 m bin edges of its profile, so distances differ a little. Moving time "
    "leaves out stops; elapsed time includes them. The speed factor is the "
    "time a standard hiker (DIN 33466) needs for that part, divided by the "
    "moving time: above 1 is faster than the standard.",
    "On generated walks by the same hiker, the speed factor ranged from about "
    "0.92 to 1.08 times the median of all walks over the stretch: a walk "
    "outside that range is marked faster or slower than usual here. It shows "
    "where time differed, not why: compare each walk's ascent over its part.",
)


def named_stretch_item(s: NamedStretchRecord) -> dict[str, Any]:
    return {
        "id": s.id,
        "name": s.name,
        "source_track_id": s.source_track_id,
        "source_kind": str(s.source_kind),
        "start_distance_m": round(s.start_distance_m, 1),
        "end_distance_m": round(s.end_distance_m, 1),
        "distance_m": round(s.distance_m, 1),
        "ascent_m": _round(s.ascent_m, 1),
        "descent_m": _round(s.descent_m, 1),
        "elevation_series": s.elevation_series,
        "point_count": s.point_count,
        "created_at_utc": _iso(s.created_at_utc),
    }


def named_stretches_report(stretches: list[NamedStretchRecord]) -> dict[str, Any]:
    """Every stored named stretch, oldest first."""
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "stretches": [named_stretch_item(s) for s in stretches],
    }


def _walk(w: StretchWalk) -> dict[str, Any]:
    rec, m = w.record, w.measured
    return {
        "track_id": rec.id,
        "name": rec.name,
        "started_at_utc": _iso(rec.started_at_utc),
        "effort": None if rec.effort is None else str(rec.effort),
        "conditions": [str(c) for c in rec.conditions],
        "from_m": round(m.start_distance_m, 1),
        "to_m": round(m.end_distance_m, 1),
        "distance_m": round(m.distance_m, 1),
        "ascent_m": _round(m.ascent_m, 1),
        "descent_m": _round(m.descent_m, 1),
        "share_walk_on_stretch": round(w.passed.walk_on_line, 3),
        "share_stretch_on_walk": round(w.passed.line_on_walk, 3),
        "moving_s": _round(m.moving_s, 0),
        "elapsed_s": _round(m.elapsed_s, 0),
        "speed_m_s": _round(m.speed_m_s, 3),
        "ascent_m_h": _round(m.ascent_m_h, 0),
        "din_moving_s": _round(w.din_moving_s, 0),
        "speed_factor": _round(w.speed_factor, 3),
        "ratio_to_median": _round(w.ratio_to_median, 3),
        "beyond_chance": w.beyond_chance,
        "moving_s_along": None
        if w.moving_along is None
        else [round(v, 0) for v in w.moving_along],
        "warnings": [{"code": str(x.code), "count": x.count} for x in m.warnings],
    }


def named_stretch_walks_report(view: StretchWalksView) -> dict[str, Any]:
    """A named stretch and every walk over it, by date. Descriptive only."""
    series = elevation_series_report(view.dem)
    if view.dem is None and view.params.elevation != "recorded":
        series = {**series, "source": "dem"}  # asked for, no walk has it
    low, high = NAMED_STRETCH_CHANCE
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "stretch": named_stretch_item(view.stretch),
        "provenance": "calculated",
        "elevation_series": series,
        "params": {
            "min_share": view.pass_params.min_share,
            "max_distance_m": view.pass_params.max_distance_m,
            "end_distance_m": view.pass_params.end_distance_m,
        },
        "chance_range": [low, high],
        "min_walks_for_chance": MIN_PASSES_FOR_CHANCE,
        "activities_compared": view.activities_compared,
        "along_distances_m": [
            round(d, 1) for d in along_positions(view.stretch.distance_m)
        ],
        "walks": [_walk(w) for w in view.walks],
        "left_out": [
            {"track_id": x.track_id, "name": x.name, "reason": x.reason}
            for x in view.left_out
        ],
        "notes": list(WALKS_NOTES),
    }
