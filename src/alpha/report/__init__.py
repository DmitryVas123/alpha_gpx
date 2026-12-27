"""JSON-ready analysis reports (DATA_MODEL.md §6, §9).

Output is deterministic: the same track and params give byte-identical JSON.
Floats are rounded here, at the boundary, never inside calculations.

One module per topic (Phase 20.3); every public name is re-exported here,
so callers import from ``alpha.report``.
"""

from alpha.report.alternatives import (
    ALTERNATIVES_NOTE,
    alternatives_report,
)
from alpha.report.baseline import (
    CONTEXT_NOTE,
    CONTEXT_PARAMS,
    METHODS_NOTE,
    baseline_report,
)
from alpha.report.check import (
    data_check_report,
    model_status_report,
)
from alpha.report.climbs import (
    CLIMB_NOTES,
    climbs_report,
)
from alpha.report.common import (
    REPORT_FORMAT_VERSION,
    SUMMARY_UNITS,
    elevation_series_report,
    stored_track_ref,
    summary_report,
    to_json,
    warning_report,
)
from alpha.report.comparison import (
    comparison_report,
)
from alpha.report.data_export import (
    DATA_EXPORT_COLUMNS,
    DATA_EXPORT_NOTE,
    TRIP_EXPORT_COLUMNS,
    data_export_csv,
    data_export_files,
    data_export_manifest,
    data_export_zip,
    trips_export_csv,
)
from alpha.report.elevation import (
    elevation_check_report,
)
from alpha.report.explanation import (
    explanation_report,
)
from alpha.report.maps import (
    basemap_download_report,
    basemap_plan_report,
)
from alpha.report.methods_along import (
    METHODS_ALONG_NOTES,
    RECORDED_NOTE,
    methods_along_report,
)
from alpha.report.named_stretches import (
    WALKS_NOTES,
    named_stretch_item,
    named_stretch_walks_report,
    named_stretches_report,
)
from alpha.report.pacing import (
    PACING_NOTES,
    pacing_report,
)
from alpha.report.paths import (
    PATH_NOTE,
    path_comparison_report,
    path_report,
)
from alpha.report.progress import (
    PROGRESS_NOTES,
    previews_report,
    progress_report,
)
from alpha.report.replay import REPLAY_NOTES, replay_report
from alpha.report.same_line import (
    SAME_LINE_NOTES,
    same_line_report,
)
from alpha.report.scenarios import (
    CLOCK_NOTE,
    DAYLIGHT_NOTE,
    PLAN_NOTE,
    PLAN_POINTS_NOTE,
    PLAN_POINTS_NOTE_OFF,
    TIMELINE_NOTE,
    daylight_report,
    heights_report,
    scenario_report,
)
from alpha.report.stretch import (
    STRETCH_NOTES,
    stretch_report,
)
from alpha.report.suggestions import (
    activity_suggestions_report,
    plan_suggestions_report,
)
from alpha.report.tracks import (
    comparison_explanation_input,
    context_report,
    file_report,
    geometry_report,
    list_item_report,
    profiles_report,
    record_report,
    route_report,
    stored_track_report,
    track_explanation_input,
    track_lines_report,
    track_report,
)
from alpha.report.trips import (
    TRIP_NOTES,
    relief_report,
    trip_ref,
    trip_report,
    trips_report,
)
from alpha.report.weather import (
    WEATHER_NOTES,
    weather_report,
)

__all__ = [
    "ALTERNATIVES_NOTE",
    "CLIMB_NOTES",
    "CLOCK_NOTE",
    "CONTEXT_NOTE",
    "CONTEXT_PARAMS",
    "DATA_EXPORT_COLUMNS",
    "DATA_EXPORT_NOTE",
    "DAYLIGHT_NOTE",
    "METHODS_ALONG_NOTES",
    "METHODS_NOTE",
    "PACING_NOTES",
    "PATH_NOTE",
    "PLAN_NOTE",
    "PLAN_POINTS_NOTE",
    "PLAN_POINTS_NOTE_OFF",
    "PROGRESS_NOTES",
    "RECORDED_NOTE",
    "REPLAY_NOTES",
    "REPORT_FORMAT_VERSION",
    "SAME_LINE_NOTES",
    "STRETCH_NOTES",
    "SUMMARY_UNITS",
    "TIMELINE_NOTE",
    "TRIP_EXPORT_COLUMNS",
    "TRIP_NOTES",
    "WALKS_NOTES",
    "WEATHER_NOTES",
    "activity_suggestions_report",
    "alternatives_report",
    "baseline_report",
    "basemap_download_report",
    "basemap_plan_report",
    "climbs_report",
    "comparison_explanation_input",
    "comparison_report",
    "context_report",
    "data_check_report",
    "data_export_csv",
    "data_export_files",
    "data_export_manifest",
    "data_export_zip",
    "daylight_report",
    "elevation_check_report",
    "elevation_series_report",
    "explanation_report",
    "file_report",
    "geometry_report",
    "heights_report",
    "list_item_report",
    "methods_along_report",
    "model_status_report",
    "named_stretch_item",
    "named_stretch_walks_report",
    "named_stretches_report",
    "pacing_report",
    "path_comparison_report",
    "path_report",
    "plan_suggestions_report",
    "previews_report",
    "profiles_report",
    "progress_report",
    "record_report",
    "relief_report",
    "replay_report",
    "route_report",
    "same_line_report",
    "scenario_report",
    "stored_track_ref",
    "stored_track_report",
    "stretch_report",
    "summary_report",
    "to_json",
    "track_explanation_input",
    "track_lines_report",
    "track_report",
    "trip_ref",
    "trip_report",
    "trips_export_csv",
    "trips_report",
    "warning_report",
    "weather_report",
]
