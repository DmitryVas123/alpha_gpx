"""Alternatives side by side (Phase 14.3)."""

from typing import Any

from alpha.application.alternatives import Alternatives
from alpha.report.common import REPORT_FORMAT_VERSION, _round, stored_track_ref

# --- alternatives side by side (Phase 14.3) ----------------------------------------


def alternatives_report(v: Alternatives) -> dict[str, Any]:
    """Two to four tracks side by side; calculated values and estimates,
    never a ranking."""

    def shares(by: dict[str, float], total: float) -> dict[str, float]:
        return {k: round(m / total, 3) for k, m in by.items()} if total > 0 else {}

    return {
        "format_version": REPORT_FORMAT_VERSION,
        "osm_available": v.osm_available,
        "items": [
            {
                "track": stored_track_ref(
                    a.record.id, a.record.source_filename, a.record.planned_track_id
                ),
                "name": a.record.name,
                "kind": str(a.record.kind),
                "provenance": "calculated",
                "distance_m": round(a.distance_m, 1),
                "ascent_m": _round(a.ascent_m, 1),
                "descent_m": _round(a.descent_m, 1),
                "max_elevation_m": _round(a.max_elevation_m, 1),
                "steep_m": round(a.steep_m, 1),
                "climbs": a.climbs,
                "largest_climb_m": _round(a.largest_climb_m, 1),
                "estimates": [
                    {
                        "provenance": "estimated",
                        "source": e.source,
                        "label": e.label,
                        "moving_s": round(e.moving_s),
                        "range_s": [round(e.range_s[0]), round(e.range_s[1])],
                    }
                    for e in a.estimates
                ],
                "paths": None
                if a.paths is None
                else {
                    "provenance": "as mapped",
                    "by_category": shares(a.paths.by_category_m, a.paths.total_m),
                    "by_surface_group": shares(
                        a.paths.by_surface_group_m, a.paths.total_m
                    ),
                },
            }
            for a in v.items
        ],
        "note": ALTERNATIVES_NOTE,
    }


ALTERNATIVES_NOTE = (
    "Side by side, not ranked: steep distance is steeper than 25 % up or "
    "down; estimated moving times exclude breaks; path types are as mapped in "
    "OpenStreetMap. Which route suits the day is your decision."
)
