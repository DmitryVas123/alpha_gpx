"""The data export (Phase 17.2)."""

import csv
import io
import zipfile
from datetime import datetime, timedelta
from typing import Any

from alpha import __version__
from alpha.application.data_export import DataExport, ExportedTrack
from alpha.domain.analysis import (
    ALGORITHM_VERSION,
    params_hash,
)
from alpha.domain.scenarios import (
    format_clock,
)
from alpha.report.common import REPORT_FORMAT_VERSION, _iso, _round, to_json
from alpha.report.tracks import stored_track_report

# --- data export (Phase 17.2) ---------------------------------------------------

# One CSV row per track. Units in the names; empty = unknown, never 0.
DATA_EXPORT_COLUMNS = (
    "track_id",
    "name",
    "kind",
    "kind_inferred_by",
    "activity_type",
    "source_file",
    "source_type",
    "started_at_utc",
    "season",
    "effort",
    "conditions",
    "equipment",
    "carried_kg",
    "planned_track_id",
    "return_way",
    "return_track_id",
    "elevation_series",
    "distance_m",
    "ascent_m",
    "descent_m",
    "min_elevation_m",
    "max_elevation_m",
    "elapsed_time_s",
    "moving_time_s",
    "stopped_time_s",
    "recording_gap_s",
    "speed_factor_din",
    "warning_count",
    "values_missing_reason",
)


TRIP_EXPORT_COLUMNS = (
    "trip_id",
    "trip_name",
    "first_date",
    "day",
    "date",
    "start_time",
    "planned_track_id",
    "activity_track_id",
)


DATA_EXPORT_NOTE = (
    "One row per stored track, values with the elevation series named in "
    "elevation_series. Empty means unknown (never 0); time values of a planned "
    "route are unknown. speed_factor_din is the DIN 33466 moving time at the "
    "standard speeds divided by the recorded moving time: above 1 is faster "
    "than the standard hiker. elapsed_time_s is moving + stopped + "
    "recording_gap_s. values_missing_reason says why a row has no values. "
    "tracks_de.csv has the same rows with semicolons and decimal commas. "
    "trips.csv has one row per trip day, with track ids. Calculated from the "
    "stored files; no coordinates or places are exported (the original files "
    "are in alpha backup)."
)


def _export_row(t: ExportedTrack) -> dict[str, Any]:
    r = t.record
    row: dict[str, Any] = {
        "track_id": r.id,
        "name": r.name,
        "kind": str(r.kind),
        "kind_inferred_by": str(r.kind_inferred_by),
        "activity_type": r.activity_type,
        "source_file": r.source_filename,
        "source_type": r.gpx_element,
        "started_at_utc": _iso(r.started_at_utc),
        "season": None if r.season is None else str(r.season),
        "effort": None if r.effort is None else str(r.effort),
        "conditions": ";".join(str(c) for c in r.conditions),
        "equipment": ";".join(str(e) for e in r.equipment),
        "carried_kg": r.carried_kg,
        "planned_track_id": r.planned_track_id,
        "return_way": None if r.return_way is None else str(r.return_way),
        "return_track_id": r.return_track_id,
        "elevation_series": None,
        "speed_factor_din": _round(t.speed_factor, 3),
        "warning_count": None,
        "values_missing_reason": t.note,
    }
    if t.view is not None:
        s = t.view.analysis.summary
        row |= {
            "elevation_series": t.view.analysis.params.elevation,
            "distance_m": _round(s.distance_m, 1),
            "ascent_m": _round(s.ascent_m, 1),
            "descent_m": _round(s.descent_m, 1),
            "min_elevation_m": _round(s.min_elevation_m, 1),
            "max_elevation_m": _round(s.max_elevation_m, 1),
            "elapsed_time_s": _round(s.elapsed_time_s, 0),
            "moving_time_s": _round(s.moving_time_s, 0),
            "stopped_time_s": _round(s.stopped_time_s, 0),
            "recording_gap_s": _round(s.recording_gap_s, 0),
            "warning_count": len(t.view.analysis.warnings),
        }
    return {c: row.get(c) for c in DATA_EXPORT_COLUMNS}


def _cell(value: Any, decimal: str) -> Any:
    if value is None:
        return ""
    if isinstance(value, float) and decimal != ".":
        return repr(value).replace(".", decimal)
    return value


def data_export_csv(export: DataExport, *, german: bool = False) -> str:
    """``tracks.csv``: comma-separated, a dot as decimal mark, one header row.
    ``german`` gives ``tracks_de.csv`` for spreadsheets set to German:
    semicolon-separated, a comma as decimal mark, the same columns and values."""
    delimiter, decimal = (";", ",") if german else (",", ".")
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=delimiter, lineterminator="\n")
    writer.writerow(DATA_EXPORT_COLUMNS)
    for t in export.tracks:
        row = _export_row(t)
        writer.writerow(_cell(row[c], decimal) for c in DATA_EXPORT_COLUMNS)
    return buffer.getvalue()


def trips_export_csv(export: DataExport) -> str:
    """``trips.csv``: one row per trip day; days refer to tracks by id."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(TRIP_EXPORT_COLUMNS)
    for trip in export.trips:
        for d in trip.days:
            day = None
            if trip.first_date is not None:
                day = (trip.first_date + timedelta(days=d.position - 1)).isoformat()
            row = (
                trip.id,
                trip.name,
                None if trip.first_date is None else trip.first_date.isoformat(),
                d.position,
                day,
                None if d.start_s is None else format_clock(d.start_s),
                d.planned_track_id,
                d.activity_track_id,
            )
            writer.writerow("" if v is None else v for v in row)
    return buffer.getvalue()


def data_export_manifest(
    export: DataExport, created_at_utc: datetime
) -> dict[str, Any]:
    p = export.params
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "package_version": __version__,
        "algorithm_version": ALGORITHM_VERSION,
        "created_at_utc": _iso(created_at_utc),
        "elevation": p.elevation,
        "params_hash": params_hash(p),
        "tracks": len(export.tracks),
        "trips": len(export.trips),
        "without_values": [
            {"track_id": t.record.id, "note": t.note}
            for t in export.tracks
            if t.view is None
        ],
        "files": {
            "tracks.csv": "one row per track (columns: see columns)",
            "tracks_de.csv": "tracks.csv for spreadsheets set to German: "
            "semicolons between values, a comma as decimal mark",
            "trips.csv": "one row per trip day (columns: see trip_columns)",
            "reports/track_<id>.json": "the stored track report (alpha show "
            "--json); none for a track without values",
        },
        "columns": list(DATA_EXPORT_COLUMNS),
        "trip_columns": list(TRIP_EXPORT_COLUMNS),
        "note": DATA_EXPORT_NOTE,
    }


def data_export_files(export: DataExport, created_at_utc: datetime) -> dict[str, bytes]:
    """The exported files by name. The CSV starts with a byte-order mark so
    spreadsheet programs read it as UTF-8."""
    files = {
        "manifest.json": to_json(data_export_manifest(export, created_at_utc)).encode(
            "utf-8"
        ),
        "tracks.csv": data_export_csv(export).encode("utf-8-sig"),
        "tracks_de.csv": data_export_csv(export, german=True).encode("utf-8-sig"),
        "trips.csv": trips_export_csv(export).encode("utf-8-sig"),
    }
    for t in export.tracks:
        if t.view is not None:
            files[f"reports/track_{t.record.id}.json"] = to_json(
                stored_track_report(t.view)
            ).encode("utf-8")
    return files


def data_export_zip(files: dict[str, bytes], folder: str) -> bytes:
    """The files in one ZIP under ``folder/``, with a fixed date on every
    entry, so the same data gives the same bytes."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(files):
            info = zipfile.ZipInfo(f"{folder}/{name}", date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, files[name])
    return buffer.getvalue()
