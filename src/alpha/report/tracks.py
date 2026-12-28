"""Reports of one track: the analysis, stored records, the list, profiles,
geometry for the local map, context, and explanation inputs.
"""

import hashlib
from collections.abc import Sequence
from dataclasses import fields
from typing import Any

from alpha.application.profiles import Profile
from alpha.application.tracks import LinesView, RouteInfo, TrackView
from alpha.domain.analysis import (
    Analysis,
    TrackSummary,
)
from alpha.domain.climbs import ClimbSection, climb_elapsed_s
from alpha.domain.geometry import TrackGeometry
from alpha.domain.profile import ProfileBin
from alpha.domain.track import Track
from alpha.gpx.reader import GpxDocument, SourceTrack
from alpha.persistence import DemProfileRecord, TrackRecord
from alpha.report.common import (
    REPORT_FORMAT_VERSION,
    _iso,
    _round,
    elevation_series_report,
    stored_track_ref,
    summary_report,
    warning_report,
)


def track_report(
    track: Track, analysis: Analysis, dem: DemProfileRecord | None = None
) -> dict[str, Any]:
    return {
        "elevation_series": elevation_series_report(dem),
        "track": {
            "name": track.name,
            "activity_type": track.activity_type,
            "kind": {
                "value": str(track.kind),
                "inferred_by": str(track.kind_inferred_by),
            },
            "elevation_source": {
                "value": str(track.elevation_source),
                "inferred_by": str(track.elevation_source_inferred_by),
            },
            "point_count": track.point_count,
            "source_segment_count": track.source_segment_count,
            "elevation_coverage": _round(track.elevation_coverage, 4),
            "time_coverage": _round(track.time_coverage, 4),
        },
        "analysis": {
            "algorithm_version": analysis.algorithm_version,
            "params_hash": analysis.params_hash,
            "params": _params(analysis),
        },
        "summary": summary_report(analysis.summary),
        "gradient_distribution_m": {
            band: _round(metres, 1)
            for band, metres in analysis.gradient_distribution.items()
        },
        "climb_sections": [_climb_report(c, analysis.profile) for c in analysis.climbs],
        "profile": [
            {
                "index": b.index,
                "start_distance_m": _round(b.start_distance_m, 1),
                "end_distance_m": _round(b.end_distance_m, 1),
                "ele_start_m": _round(b.ele_start_m, 1),
                "ele_end_m": _round(b.ele_end_m, 1),
                "ele_change_m": _round(b.ele_change_m, 2),
                "gradient_percent": _round(b.gradient_percent, 2),
                "elapsed_s": _round(b.elapsed_s, 1),
            }
            for b in analysis.profile
        ],
        "warnings": [warning_report(w) for w in analysis.warnings],
    }


def _params(analysis: Analysis) -> dict[str, Any]:
    p = analysis.params
    result: dict[str, Any] = {
        f.name: getattr(p, f.name) for f in fields(p) if f.name != "quality"
    }
    result["quality"] = {f.name: getattr(p.quality, f.name) for f in fields(p.quality)}
    return result


def file_report(
    file_name: str,
    data: bytes,
    doc: GpxDocument,
    results: Sequence[tuple[SourceTrack, Analysis]],
) -> dict[str, Any]:
    """Full report for one GPX file: file facts, then one entry per track."""
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "file": {
            "name": file_name,
            "sha256": hashlib.sha256(data).hexdigest(),
            "size_bytes": len(data),
            "creator": doc.creator,
            "gpx_version": doc.gpx_version,
            "waypoint_count": doc.waypoint_count,
        },
        "warnings": [warning_report(w) for w in doc.warnings],
        "tracks": [
            {
                "source": {
                    "element": str(source.element),
                    "index": source.index_in_element,
                },
                "read_warnings": [warning_report(w) for w in source.read_warnings],
                **track_report(source.track, analysis),
            }
            for source, analysis in results
        ],
    }


def _climb_report(
    c: ClimbSection | None, profile: Sequence[ProfileBin] = ()
) -> dict[str, Any] | None:
    if c is None:
        return None
    elapsed = climb_elapsed_s(tuple(profile), c) if profile else None
    return {
        "direction": str(c.direction),
        "start_distance_m": _round(c.start_distance_m, 1),
        "end_distance_m": _round(c.end_distance_m, 1),
        "elevation_change_m": _round(c.elevation_change_m, 1),
        "mean_gradient_percent": _round(c.mean_gradient_percent, 2),
        "max_bin_gradient_percent": _round(c.max_bin_gradient_percent, 2),
        "start_bin": c.start_bin,
        "end_bin": c.end_bin,
        # Observed (recorded times): stops included; null for a plan.
        "elapsed_s": _round(elapsed, 0),
        "rate_m_h": None
        if elapsed is None
        else round(c.elevation_change_m / elapsed * 3600),
    }


def record_report(r: TrackRecord) -> dict[str, Any]:
    """Stored track metadata (no points, no coordinates)."""
    return {
        "id": r.id,
        "source_file_id": r.source_file_id,
        "source_filename": r.source_filename,
        "gpx_element": r.gpx_element,
        "index_in_element": r.index_in_element,
        "name": r.name,
        "activity_type": r.activity_type,
        "kind": {"value": str(r.kind), "inferred_by": str(r.kind_inferred_by)},
        "elevation_source": {
            "value": str(r.elevation_source),
            "inferred_by": str(r.elevation_source_inferred_by),
        },
        "planned_track_id": r.planned_track_id,
        "point_count": r.point_count,
        "has_elevation": r.has_elevation,
        "has_timestamps": r.has_timestamps,
        "started_at_utc": _iso(r.started_at_utc),
        "effort": None if r.effort is None else str(r.effort),
        "conditions": [str(c) for c in r.conditions],
        "equipment": [str(e) for e in r.equipment],
        "carried_kg": r.carried_kg,
        "season": None if r.season is None else str(r.season),
        "return_way": None if r.return_way is None else str(r.return_way),
        "return_track_id": r.return_track_id,
        "imported_at_utc": _iso(r.imported_at_utc),
        "read_warnings": [warning_report(w) for w in r.read_warnings],
    }


def list_item_report(
    record: TrackRecord, summary: TrackSummary, dem_datasets: Sequence[str] = ()
) -> dict[str, Any]:
    return {
        "record": record_report(record),
        "summary": summary_report(summary),
        "dem_datasets": list(dem_datasets),
    }


def profiles_report(profiles: Sequence[Profile], active: Profile) -> dict[str, Any]:
    """Local profiles (ADR-021). Paths are not reported: the page needs only
    names, and the folder layout stays on this computer."""
    return {
        "active": active.name,
        "profiles": [
            {"name": p.name, "synthetic_data": p.synthetic, "active": p == active}
            for p in profiles
        ],
    }


def geometry_report(ref: dict[str, Any], geometry: TrackGeometry) -> dict[str, Any]:
    """Coordinates for the local map (ADR-022). The only output of ALPHA
    with coordinates: served to the page, never printed by the CLI, logged,
    put into another report, or sent to a language model."""
    parts = [
        {
            "lat_deg": [round(float(v), 6) for v in part.lat_deg],
            "lon_deg": [round(float(v), 6) for v in part.lon_deg],
            "distance_m": [round(float(v), 1) for v in part.distance_m],
        }
        for part in geometry.parts
    ]
    lats = [v for p in parts for v in p["lat_deg"]]
    lons = [v for p in parts for v in p["lon_deg"]]
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "track": ref,
        "tolerance_m": geometry.tolerance_m,
        "point_count_raw": geometry.point_count_raw,
        "point_count": geometry.point_count,
        "bbox_deg": [min(lons), min(lats), max(lons), max(lats)] if lats else None,
        "parts": parts,
    }


def track_lines_report(views: Sequence[LinesView], spacing_m: float) -> dict[str, Any]:
    """Every track as evenly spaced points for the map of all hikes (Phase
    21, ADR-049). Like the geometry report, for the local page only: never
    printed by the CLI, logged, exported, or sent to a language model. Five
    decimals (about a metre) are enough at a spacing of 10 m or more."""
    tracks: list[dict[str, Any]] = []
    lats: list[float] = []
    lons: list[float] = []
    for v in views:
        parts = []
        for part in v.lines.parts:
            lat = [round(float(x), 5) for x in part.lat_deg]
            lon = [round(float(x), 5) for x in part.lon_deg]
            parts.append({"lat_deg": lat, "lon_deg": lon})
            lats += lat
            lons += lon
        tracks.append({"id": v.record.id, "parts": parts})
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "spacing_m": spacing_m,
        "track_count": len(tracks),
        "point_count": len(lats),
        "bbox_deg": [min(lons), min(lats), max(lons), max(lats)] if lats else None,
        "tracks": tracks,
    }


def context_report(r: TrackRecord) -> dict[str, Any]:
    """The season and the user's notes of a track (fixed values only), for
    explanations (Phase 12)."""
    return {
        "season": None if r.season is None else str(r.season),
        "conditions": [str(c) for c in r.conditions],
        "equipment": [str(e) for e in r.equipment],
    }


def comparison_explanation_input(
    comparison: dict[str, Any],
    paths: dict[str, Any] | None,
    records: tuple[TrackRecord, ...] | None = None,
) -> dict[str, Any]:
    """What the comparison explanation reads: the comparison report, when
    OSM data exists the path comparison report under ``paths``, and the
    season and notes of A and B under ``context``."""
    out = {**comparison, "paths": paths}
    if records is not None:
        out["context"] = {
            "a": context_report(records[0]),
            "b": context_report(records[1]),
        }
    return out


def track_explanation_input(view: TrackView) -> dict[str, Any]:
    """What the track explanation reads: the stored track report and the
    season and notes under ``context``."""
    return {**stored_track_report(view), "context": context_report(view.record)}


def stored_track_report(view: TrackView) -> dict[str, Any]:
    """``alpha show ID --json`` and ``GET /tracks/{id}``."""
    r = view.record
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "stored": stored_track_ref(r.id, r.source_filename, r.planned_track_id),
        **track_report(view.track, view.analysis, view.dem),
        "route": route_report(view.route),
    }


def route_report(route: RouteInfo | None) -> dict[str, Any] | None:
    """A planned route's way back (Phase 15, ADR-035); null for other
    tracks. Distances only, never coordinates."""
    if route is None:
        return None
    return {
        "return_way": None if route.return_way is None else str(route.return_way),
        "return_track_id": route.return_track_id,
        "end_to_start_m": _round(route.end_to_start_m, 0),
        "turnaround_distance_m": _round(route.turnaround_distance_m, 1),
        "back_reversed": route.back_reversed,
        "gap_m": _round(route.gap_m, 0),
        "legs": [
            {
                "track_id": leg.track_id,
                "reversed": leg.reversed,
                "distance_m": _round(leg.summary.distance_m, 1),
                "ascent_m": _round(leg.summary.ascent_m, 1),
                "descent_m": _round(leg.summary.descent_m, 1),
            }
            for leg in route.legs
        ],
    }
