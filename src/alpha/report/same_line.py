"""Walks of the same line (Phase 15.3, ADR-034)."""

import math
from typing import Any

from alpha.application.same_line import SameLineView
from alpha.domain.line_comparison import STRETCH_CHANCE
from alpha.report.common import (
    REPORT_FORMAT_VERSION,
    _iso,
    _round,
    elevation_series_report,
    stored_track_ref,
)

# --- walks of the same line (Phase 15.3, ADR-034) --------------------------------

SAME_LINE_NOTES = (
    "Each walk is matched to this activity's line every 50 m; its moving and "
    "not-moving time go to the stretch of the line it was on. Time more than "
    "50 m from the line counts as outside the line.",
    "The speed factor of a stretch is the time a standard hiker (DIN 33466) "
    "needs for the stretch in the walk's direction, divided by the walk's "
    "moving time there; unknown where the walk covered less than 80 % of the "
    "stretch. The minutes compare a walk the same way round with this "
    "activity. It shows where a walk took longer, not why.",
    "On generated repeats by the same hiker, a stretch's moving time against "
    "this activity's ranged from about 0.90 to 1.12 times in five stretches "
    "(0.92 to 1.08 in three, 0.85 to 1.16 in ten): a difference in that range "
    "is not distinguishable from chance. Differences outside it are marked.",
)


def _shown_minutes(seconds: float) -> int:
    """Whole minutes as the page and the CLI show a time (half up)."""
    return math.floor(round(seconds, 0) / 60 + 0.5)


def _minutes_apart(
    moving_s: float, reference_s: float, difference_s: float | None
) -> int | None:
    """The difference of the two times as shown, so it adds up on the page."""
    if difference_s is None:
        return None
    return _shown_minutes(moving_s) - _shown_minutes(reference_s)


def same_line_report(view: SameLineView) -> dict[str, Any]:
    """One activity and the walks that follow its line, stretch by stretch.
    Distances along the line and times; no coordinates."""
    r, c, lp = view.record, view.comparison, view.params
    ref_moving = (
        {} if c is None else {x.index: x.moving_s for x in c.walks[0].stretches}
    )
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "track": stored_track_ref(r.id, r.source_filename, r.planned_track_id),
        "provenance": "calculated",
        "analysis": {
            "algorithm_version": view.analysis.algorithm_version,
            "params_hash": view.analysis.params_hash,
        },
        "elevation_series": elevation_series_report(view.dem),
        "params": {
            "stretches": lp.stretches,
            "max_distance_m": lp.max_distance_m,
            "min_share": lp.min_share,
            "min_coverage": lp.min_coverage,
        },
        "chance_range": None
        if lp.stretches not in STRETCH_CHANCE
        else list(STRETCH_CHANCE[lp.stretches]),
        "unknown_reason": view.unknown_reason,
        "activities_compared": view.activities_compared,
        "along_distances_m": []
        if c is None
        else [round(d, 1) for d in c.along_distances_m],
        "stretches": []
        if c is None
        else [
            {
                "index": x.index,
                "start_distance_m": round(x.start_distance_m, 1),
                "end_distance_m": round(x.end_distance_m, 1),
                "ascent_m": _round(x.ascent_m, 1),
                "descent_m": _round(x.descent_m, 1),
            }
            for x in c.stretches
        ],
        "walks": []
        if c is None
        else [
            {
                "track_id": w.track_id,
                "name": view.walks[w.track_id].name,
                "started_at_utc": _iso(view.walks[w.track_id].started_at_utc),
                "reference": w.track_id == r.id,
                "direction": "reversed" if w.reversed else "same",
                "share": round(w.score, 3),
                "moving_time_s": round(w.moving_s, 0),
                "outside_moving_s": round(w.outside_moving_s, 0),
                "outside_not_moving_s": round(w.outside_not_moving_s, 0),
                "start_distance_m": _round(w.start_distance_m, 0),
                "end_distance_m": _round(w.end_distance_m, 0),
                "moving_s_along": None
                if w.moving_along is None
                else [_round(v, 0) for v in w.moving_along],
                "stretches": [
                    {
                        "index": x.index,
                        "moving_s": round(x.moving_s, 0),
                        "not_moving_s": round(x.not_moving_s, 0),
                        "coverage": round(x.coverage, 3),
                        "din_moving_s": _round(x.din_moving_s, 0),
                        "speed_factor": _round(x.speed_factor, 3),
                        "vs_reference_s": _round(x.vs_reference_s, 0),
                        "vs_reference_min": _minutes_apart(
                            x.moving_s, ref_moving[x.index], x.vs_reference_s
                        ),
                        "beyond_chance": x.beyond_chance,
                    }
                    for x in w.stretches
                ],
            }
            for w in c.walks
        ],
        "left_out": [
            {"track_id": x.track_id, "name": x.name, "reason": x.reason}
            for x in view.left_out
        ],
        "notes": list(SAME_LINE_NOTES),
    }
