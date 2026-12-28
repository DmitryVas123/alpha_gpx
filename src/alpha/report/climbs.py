"""Climb performance (Phase 16.3, ADR-040)."""

from typing import Any

from alpha.application.climbs import ClimbsView
from alpha.domain.climb_performance import CLIMB_CHANCE, ClimbAttempt, against_reference
from alpha.report.common import (
    REPORT_FORMAT_VERSION,
    _iso,
    _round,
    elevation_series_report,
    stored_track_ref,
)

# --- climb performance (Phase 16.3, ADR-040) --------------------------------------

CLIMB_NOTES = (
    "The same climb is found by shape: an uphill climb section of another "
    "activity that runs within 50 m of this one for at least 80 % of both. A "
    "walk that joined the climb partway, or went on climbing beyond it, has a "
    "different climb section and is not listed.",
    "Moving time leaves out stops on the climb; elapsed time includes them. "
    "The rate is the climb's net gain per moving hour. The speed factor is the "
    "time a standard hiker (DIN 33466) needs for the climb, divided by the "
    "moving time: above 1 is faster than the standard.",
    "On generated repeats by the same hiker, the moving time on one climb "
    "ranged from about 0.91 to 1.10 times another walk's: a difference in that "
    "range is not distinguishable from day-to-day pace. Differences outside it "
    "are marked. It shows how long a walk took, not why.",
    "Each walk is set against the first on the first walk's climb, at the "
    "walk's own pace (its speed factor): two climb sections of the same climb "
    "can start or end a little apart, and their own times would compare "
    "climbs of different size.",
)


def _climb_attempt(a: ClimbAttempt) -> dict[str, Any]:
    return {
        "climb_index": a.climb_index,
        "share": round(a.score, 3),
        "length_m": round(a.length_m, 0),
        "gain_m": round(a.gain_m, 0),
        "moving_time_s": _round(a.moving_s, 0),
        "elapsed_time_s": _round(a.elapsed_s, 0),
        "ascent_rate_m_h": _round(a.rate_m_h, 0),
        "din_moving_s": _round(a.din_moving_s, 0),
        "speed_factor": _round(a.speed_factor, 3),
    }


def climbs_report(view: ClimbsView) -> dict[str, Any]:
    """Each uphill climb of a track and every walk up the same climb.
    Distances along each track and times; no coordinates."""
    r = view.record
    low, high = CLIMB_CHANCE

    def attempt(a: ClimbAttempt, first: ClimbAttempt) -> dict[str, Any]:
        rec = view.records[a.track_id]
        vs, beyond = against_reference(a, first)
        return {
            "track_id": a.track_id,
            "name": rec.name,
            "started_at_utc": _iso(rec.started_at_utc),
            "reference": a is first,
            "effort": None if rec.effort is None else str(rec.effort),
            "conditions": [str(c) for c in rec.conditions],
            **_climb_attempt(a),
            "vs_reference_s": _round(vs, 0),
            "beyond_chance": beyond,
        }

    return {
        "format_version": REPORT_FORMAT_VERSION,
        "track": stored_track_ref(r.id, r.source_filename, r.planned_track_id),
        "kind": str(r.kind),
        "provenance": "calculated",
        "analysis": {
            "algorithm_version": view.analysis.algorithm_version,
            "params_hash": view.analysis.params_hash,
        },
        "elevation_series": elevation_series_report(view.dem),
        "params": {
            "min_share": view.params.min_share,
            "max_distance_m": view.params.max_distance_m,
        },
        "chance_range": [low, high],
        "activities_compared": view.activities_compared,
        "climbs": [
            {
                "index": w.index,
                "start_distance_m": round(w.climb.start_distance_m, 1),
                "end_distance_m": round(w.climb.end_distance_m, 1),
                "gain_m": round(w.climb.elevation_change_m, 0),
                "mean_gradient_percent": round(w.climb.mean_gradient_percent, 1),
                "attempts": [attempt(a, w.attempts[0]) for a in w.attempts],
            }
            for w in view.climbs
        ],
        "left_out": [
            {"track_id": x.track_id, "name": x.name, "reason": x.reason}
            for x in view.left_out
        ],
        "notes": list(CLIMB_NOTES),
    }
