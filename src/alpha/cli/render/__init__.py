"""Plain-text rendering for the CLI. Formatting only: no calculations.

One module per topic (Phase 20.3); every public name is re-exported here,
so callers import from ``alpha.cli.render``.
"""

from alpha.cli.render.activity import (
    methods_along,
    pacing,
    replay,
    same_line,
    stretch,
)
from alpha.cli.render.baseline import (
    baseline,
)
from alpha.cli.render.climbs import (
    climbs,
)
from alpha.cli.render.common import (
    UNKNOWN,
    hm,
    km,
    m,
)
from alpha.cli.render.comparison import (
    comparison,
)
from alpha.cli.render.data import (
    archive_summary,
    backup_created,
    backup_list,
    data_check,
    data_export,
    import_summary,
    model_status,
    restore_plan,
    restored,
)
from alpha.cli.render.downloads import (
    map_download,
    map_plan,
    osm_download,
    osm_plan,
)
from alpha.cli.render.elevation import (
    elevation,
    enrich_batch,
    tile_plan,
)
from alpha.cli.render.explanation import (
    explanation,
)
from alpha.cli.render.paths import (
    path_comparison,
    paths,
)
from alpha.cli.render.progress import (
    progress,
)
from alpha.cli.render.scenarios import (
    alternatives,
    daylight_lines,
    height_lines,
    plan_against_activity,
    plan_export,
    route,
    scenarios,
)
from alpha.cli.render.stretches import (
    named_stretch_line,
    named_stretch_list,
    stretch_walks,
)
from alpha.cli.render.suggestions import (
    activity_suggestions,
    plan_suggestions,
)
from alpha.cli.render.tracks import (
    analysis,
    attribution,
    elevation_line,
    file_header,
    inspected_track,
    record_line,
    track_list,
    track_title,
    warnings,
)
from alpha.cli.render.trips import (
    trip,
    trip_list,
)
from alpha.cli.render.weather import (
    weather,
)

__all__ = [
    "UNKNOWN",
    "activity_suggestions",
    "alternatives",
    "analysis",
    "archive_summary",
    "attribution",
    "backup_created",
    "backup_list",
    "baseline",
    "climbs",
    "comparison",
    "data_check",
    "data_export",
    "daylight_lines",
    "elevation",
    "elevation_line",
    "enrich_batch",
    "explanation",
    "file_header",
    "height_lines",
    "hm",
    "import_summary",
    "inspected_track",
    "km",
    "m",
    "map_download",
    "map_plan",
    "methods_along",
    "model_status",
    "named_stretch_line",
    "named_stretch_list",
    "osm_download",
    "osm_plan",
    "pacing",
    "path_comparison",
    "paths",
    "plan_against_activity",
    "plan_export",
    "plan_suggestions",
    "progress",
    "record_line",
    "replay",
    "restore_plan",
    "restored",
    "route",
    "same_line",
    "scenarios",
    "stretch",
    "stretch_walks",
    "tile_plan",
    "track_list",
    "track_title",
    "trip",
    "trip_list",
    "warnings",
    "weather",
]
