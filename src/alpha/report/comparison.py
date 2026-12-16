"""Comparison of two tracks."""

from typing import Any

from alpha.application.scenarios import PlanAgainstActivity
from alpha.domain.comparison import ComparisonResult
from alpha.persistence import DemProfileRecord
from alpha.report.common import (
    REPORT_FORMAT_VERSION,
    SUMMARY_UNITS,
    _round,
    elevation_series_report,
)
from alpha.report.scenarios import _plan_report
from alpha.report.tracks import _climb_report


def comparison_report(
    ref_a: dict[str, Any],
    ref_b: dict[str, Any],
    result: ComparisonResult,
    dem_a: DemProfileRecord | None = None,
    dem_b: DemProfileRecord | None = None,
    plan: PlanAgainstActivity | None = None,
) -> dict[str, Any]:
    """B compared against A. Unknown values are null, never zero."""

    def decimals(metric: str) -> int:
        return SUMMARY_UNITS[metric][1]

    return {
        "format_version": REPORT_FORMAT_VERSION,
        "a": ref_a,
        "b": ref_b,
        "analysis": {
            "algorithm_version": result.algorithm_version,
            "params_hash": result.params_hash,
        },
        "metrics": [
            {
                "metric": d.metric,
                "unit": SUMMARY_UNITS[d.metric][0],
                "a": _round(d.a, decimals(d.metric)),
                "b": _round(d.b, decimals(d.metric)),
                "delta": _round(d.delta, decimals(d.metric)),
                "ratio": _round(d.ratio, 4),
                "material": d.material,
            }
            for d in result.metrics
        ],
        "gradient_bands_m": [
            {
                "band": b.band,
                "a": _round(b.a_m, 1),
                "b": _round(b.b_m, 1),
                "delta": _round(b.delta_m, 1),
                "material": b.material,
            }
            for b in result.bands
        ],
        "biggest_climb": {
            "a": _climb_report(result.biggest_climb_a),
            "b": _climb_report(result.biggest_climb_b),
        },
        "steepest_climb": {
            "a": _climb_report(result.steepest_climb_a),
            "b": _climb_report(result.steepest_climb_b),
        },
        "notes": list(result.notes),
        "elevation_series": {
            "a": elevation_series_report(dem_a),
            "b": elevation_series_report(dem_b),
        },
        "plan_against_activity": _plan_report(plan),
    }
