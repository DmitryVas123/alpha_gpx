"""A stretch of the profile (Phase 20.2, ADR-048)."""

from typing import Any

from alpha.application.stretch import StretchView
from alpha.report.common import (
    REPORT_FORMAT_VERSION,
    _round,
    elevation_series_report,
    stored_track_ref,
)

# --- a stretch of the profile (Phase 20.2, ADR-048) -----------------------------

STRETCH_NOTES = (
    "The stretch is widened to whole 50 m bins of the profile.",
    "Ascent and descent count climbs of at least 3 m, as for the whole track; "
    "net change and average gradient come from the profile.",
)


def stretch_report(view: StretchView) -> dict[str, Any]:
    """A stretch chosen on the profile. Descriptive only."""
    r, s = view.record, view.stretch
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "track": stored_track_ref(r.id, r.source_filename, r.planned_track_id),
        "provenance": "calculated",
        "analysis": {
            "algorithm_version": view.analysis.algorithm_version,
            "params_hash": view.analysis.params_hash,
        },
        "elevation_series": elevation_series_report(view.dem),
        "requested": {
            "from_m": round(s.requested_from_m, 1),
            "to_m": round(s.requested_to_m, 1),
        },
        "start_distance_m": round(s.start_distance_m, 1),
        "end_distance_m": round(s.end_distance_m, 1),
        "distance_m": round(s.distance_m, 1),
        "first_bin": s.first_bin,
        "last_bin": s.last_bin,
        "ele_start_m": _round(s.ele_start_m, 1),
        "ele_end_m": _round(s.ele_end_m, 1),
        "net_change_m": _round(s.net_change_m, 1),
        "average_gradient_percent": _round(s.average_gradient_percent, 1),
        "ascent_m": _round(s.ascent_m, 1),
        "descent_m": _round(s.descent_m, 1),
        "min_elevation_m": _round(s.min_elevation_m, 1),
        "max_elevation_m": _round(s.max_elevation_m, 1),
        "steepest_up_percent": _round(s.steepest_up_percent, 1),
        "steepest_down_percent": _round(s.steepest_down_percent, 1),
        "elapsed_s": _round(s.elapsed_s, 0),
        "moving_s": _round(s.moving_s, 0),
        "not_moving_s": _round(s.not_moving_s, 0),
        "speed_m_s": _round(s.speed_m_s, 3),
        "ascent_m_h": _round(s.ascent_m_h, 0),
        "descent_m_h": _round(s.descent_m_h, 0),
        "warnings": [{"code": str(w.code), "count": w.count} for w in s.warnings],
        "notes": list(STRETCH_NOTES),
    }
