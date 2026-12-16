"""The elevation check of a track against a terrain model."""

from typing import Any

from alpha.application.elevation import ElevationView
from alpha.domain.reference_elevation import ElevationDrift
from alpha.domain.terrain import TerrainSlopeSummary
from alpha.report.common import (
    REPORT_FORMAT_VERSION,
    _round,
    elevation_series_report,
    warning_report,
)


def elevation_check_report(ref: dict[str, Any], view: ElevationView) -> dict[str, Any]:
    """Recorded elevation compared with a stored DEM profile (ADR-012)."""
    p, c = view.profile, view.comparison
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "track": ref,
        "elevation_series": elevation_series_report(p),
        "tiles": list(p.tiles),
        "downloaded_tiles": list(view.downloaded_tiles),
        "reused_stored_profile": view.reused,
        "comparison": {
            "provenance": "calculated",
            "difference": "recorded minus DEM",
            "compared_points": c.compared_points,
            "reference_coverage": _round(c.reference_coverage, 4),
            "median_difference_m": _round(c.median_difference_m, 1),
            "mean_difference_m": _round(c.mean_difference_m, 1),
            "std_difference_m": _round(c.std_difference_m, 1),
            "p95_abs_difference_m": _round(c.p95_abs_difference_m, 1),
            "max_abs_difference_m": _round(c.max_abs_difference_m, 1),
            "max_abs_difference_at_m": _round(c.max_abs_difference_at_m, 0),
            "ascent_recorded_m": _round(c.ascent_recorded_m, 1),
            "descent_recorded_m": _round(c.descent_recorded_m, 1),
            "ascent_dem_m": _round(c.ascent_reference_m, 1),
            "descent_dem_m": _round(c.descent_reference_m, 1),
            "drift": _drift_report(c.drift),
        },
        "warnings": [warning_report(w) for w in c.warnings],
        "terrain_slope": _slope_report(view.slope),
        "terrain_slope_note": view.slope_note,
    }


def _slope_report(s: TerrainSlopeSummary | None) -> dict[str, Any] | None:
    if s is None:
        return None
    return {
        "provenance": "calculated",
        "meaning": "steepness of the ground around the track, not the track "
        "gradient and not a hazard rating",
        "baseline_m": s.baseline_m,
        "bands_m": [
            {"band_deg": b.label, "distance_m": _round(b.distance_m, 0)}
            for b in s.bands
        ],
        "unknown_m": _round(s.unknown_m, 0),
        "median_deg": _round(s.median_deg, 1),
        "p90_deg": _round(s.p90_deg, 1),
        "max_deg": _round(s.max_deg, 1),
        "max_at_m": _round(s.max_at_m, 0),
    }


def _drift_report(d: ElevationDrift | None) -> dict[str, Any] | None:
    if d is None:
        return None
    return {
        "range_m": _round(d.range_m, 1),
        "start_m": _round(d.start_m, 1),
        "end_m": _round(d.end_m, 1),
        "min_m": _round(d.min_m, 1),
        "min_at_m": _round(d.min_at_m, 0),
        "max_m": _round(d.max_m, 1),
        "max_at_m": _round(d.max_at_m, 0),
        "window_m": d.window_m,
    }
