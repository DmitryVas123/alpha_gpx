"""Shared pieces of every report: the format version, rounding, summaries,
warnings, track references, and JSON output.
"""

import json
from dataclasses import fields
from datetime import UTC, datetime
from typing import Any

from alpha.domain.analysis import (
    TrackSummary,
)
from alpha.domain.quality import QualityWarning
from alpha.persistence import DemProfileRecord

# Raised whenever a report gains, loses, or renames a field; the history of
# every version is in DATA_MODEL.md §6.1 ("Format history").
REPORT_FORMAT_VERSION = "56"


def elevation_series_report(dem: DemProfileRecord | None) -> dict[str, Any]:
    """Which elevation the elevation-dependent values use. DEM provenance and
    the dataset's attribution travel with every result derived from it."""
    if dem is None:  # same keys either way, so CLI and API JSON are identical
        return {
            "source": "recorded",
            **dict.fromkeys(
                (
                    "dataset_id",
                    "dataset_name",
                    "resolution_m",
                    "surface",
                    "vertical_datum",
                    "sample_spacing_m",
                    "retrieved_at_utc",
                    "attribution",
                )
            ),
        }
    return {
        "source": "dem",
        "dataset_id": dem.dataset_id,
        "dataset_name": dem.dataset_name,
        "resolution_m": dem.resolution_m,
        "surface": dem.surface,
        "vertical_datum": dem.vertical_datum,
        "sample_spacing_m": dem.sample_spacing_m,
        "retrieved_at_utc": dem.retrieved_at_utc.isoformat(),
        "attribution": dem.attribution,
    }


# Summary field -> (unit, decimals). Every summary value is calculated from the
# GPX; a missing value is reported as "unknown", never as zero.
SUMMARY_UNITS: dict[str, tuple[str, int]] = {
    "distance_m": ("m", 1),
    "distance_raw_m": ("m", 1),
    "distance_3d_m": ("m", 1),
    "ascent_m": ("m", 1),
    "descent_m": ("m", 1),
    "min_elevation_m": ("m", 1),
    "max_elevation_m": ("m", 1),
    "elapsed_time_s": ("s", 1),
    "moving_time_s": ("s", 1),
    "stopped_time_s": ("s", 1),
    "recording_gap_s": ("s", 1),
    "stop_count": ("count", 0),
    "distance_while_stopped_m": ("m", 1),
}


def _round(value: float | None, decimals: int) -> float | int | None:
    if value is None:
        return None
    if decimals == 0:
        return round(value)
    rounded = round(float(value), decimals)
    return 0.0 if rounded == 0 else rounded  # avoid "-0.0"


def summary_report(summary: TrackSummary) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for f in fields(summary):
        unit, decimals = SUMMARY_UNITS[f.name]
        value = getattr(summary, f.name)
        result[f.name] = {
            "value": _round(value, decimals),
            "unit": unit,
            "provenance": "unknown" if value is None else "calculated",
        }
    return result


def warning_report(w: QualityWarning) -> dict[str, Any]:
    report: dict[str, Any] = {"code": str(w.code), "message": w.message}
    if w.count is not None:
        report["count"] = w.count
    if w.point_indices:
        report["point_indices"] = list(w.point_indices)
    if w.bin_indices:
        report["bin_indices"] = list(w.bin_indices)
    return report


def to_json(report: dict[str, Any]) -> str:
    return json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def error_json(message: str, exit_code: int | None = None) -> str:
    """A command-line error as one JSON line, the API's error shape
    (``{"error": {"message", "exit_code"}}``), for ``--json`` on stderr."""
    body: dict[str, Any] = {"message": message}
    if exit_code is not None:
        body["exit_code"] = exit_code
    return json.dumps({"error": body}, ensure_ascii=False) + "\n"


def stored_track_ref(
    track_id: int, source_filename: str, planned_track_id: int | None
) -> dict[str, Any]:
    return {
        "id": track_id,
        "source_filename": source_filename,
        "planned_track_id": planned_track_id,
    }


def _iso(value: datetime | None) -> str | None:
    return None if value is None else value.astimezone(UTC).isoformat()
