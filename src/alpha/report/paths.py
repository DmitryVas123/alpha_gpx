"""Path type and surface (OpenStreetMap) of a track and of a plan against an
activity.
"""

from typing import Any

from alpha.application.paths import PathComparisonView, PathView
from alpha.domain.paths import PathDifference, PathSummary, surface_group
from alpha.report.common import REPORT_FORMAT_VERSION

PATH_NOTE = (
    "What OpenStreetMap contributors have mapped near the track: path type and "
    "surface, as mapped. Not a difficulty or safety rating. 'unmatched': no "
    "mapped way within max_distance_m (off-trail, or missing in OSM); "
    "'not_covered': outside the OSM regions that were read."
)


def _path_summary(s: PathSummary) -> dict[str, Any]:
    def metres(d: dict[str, float]) -> dict[str, float]:
        return {k: round(v, 1) for k, v in d.items()}

    return {
        "total_m": round(s.total_m, 1),
        "matched_m": round(s.matched_m, 1),
        "unmatched_m": round(s.unmatched_m, 1),
        "not_covered_m": round(s.not_covered_m, 1),
        "by_category_m": metres(s.by_category_m),
        "by_surface_group_m": metres(s.by_surface_group_m),
        "by_surface_m": metres(s.by_surface_m),
    }


def _path_source(view: PathView) -> dict[str, Any]:
    return {
        "data": "OpenStreetMap",
        "attribution": view.source.get("attribution"),
        "regions": [
            {"id": r["id"], "name": r["name"]} for r in view.source.get("regions", [])
        ],
        "created_utc": view.source.get("created_utc"),
    }


def path_report(ref: dict[str, Any], view: PathView) -> dict[str, Any]:
    """Path type and surface along a track (ADR-025). No coordinates."""
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "track": ref,
        "provenance": "as mapped",
        "source": _path_source(view),
        "params": {"max_distance_m": view.params.max_distance_m},
        "note": PATH_NOTE,
        "total": _path_summary(view.total),
        "climb_sections": [
            {
                "direction": str(c.direction),
                "start_distance_m": round(c.start_distance_m, 1),
                "end_distance_m": round(c.end_distance_m, 1),
                "paths": _path_summary(summary),
            }
            for c, summary in view.sections
        ],
        "bins": [
            {
                "start_distance_m": round(b.start_distance_m, 1),
                "end_distance_m": round(b.end_distance_m, 1),
                "status": b.status,
                "category": b.category,
                "highway": b.highway,
                "surface": b.surface,
                "surface_group": (
                    surface_group(b.surface) if b.status == "matched" else None
                ),
                "tracktype": b.tracktype,
            }
            for b in view.bins
        ],
    }


def _share(m: float, total_m: float) -> float | None:
    return round(m / total_m, 3) if total_m > 0 else None


def _path_differences(
    rows: tuple[PathDifference, ...], total_a: float, total_b: float
) -> list[dict[str, Any]]:
    return [
        {
            "key": r.key,
            "a_m": round(r.a_m, 1),
            "b_m": round(r.b_m, 1),
            "delta_m": round(r.delta_m, 1),
            "a_share": _share(r.a_m, total_a),
            "b_share": _share(r.b_m, total_b),
        }
        for r in rows
    ]


def path_comparison_report(
    ref_a: dict[str, Any], ref_b: dict[str, Any], view: PathComparisonView
) -> dict[str, Any]:
    """Path type and surface of B against A (ADR-025). Shares are of each
    track's whole length, so unmatched parts are visible. No coordinates."""
    c = view.comparison

    def coverage(s: PathSummary) -> dict[str, float]:
        return {
            "total_m": round(s.total_m, 1),
            "matched_m": round(s.matched_m, 1),
            "unmatched_m": round(s.unmatched_m, 1),
            "not_covered_m": round(s.not_covered_m, 1),
        }

    return {
        "format_version": REPORT_FORMAT_VERSION,
        "a": ref_a,
        "b": ref_b,
        "provenance": "as mapped",
        "source": _path_source(view.a),
        "params": {"max_distance_m": view.a.params.max_distance_m},
        "note": PATH_NOTE,
        "coverage": {"a": coverage(c.a), "b": coverage(c.b)},
        "by_category": _path_differences(c.by_category, c.a.total_m, c.b.total_m),
        "by_surface_group": _path_differences(
            c.by_surface_group, c.a.total_m, c.b.total_m
        ),
    }
