"""Command-line entry point: the argument parser and the dispatch to a command."""

import argparse
import os
from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path
from typing import TextIO

from alpha import __version__
from alpha.application.basemap import DEFAULT_MARGIN_M, DEFAULT_MAX_MB, DEFAULT_MAX_ZOOM
from alpha.application.profiles import (
    DEFAULT_PROFILE,
    ProfileError,
    open_profile,
)
from alpha.cli.app.activity import (
    _climbs,
    _methods_along,
    _pacing,
    _replay,
    _same_line,
    _stretch,
    _suggest_activities,
    _suggest_plan,
)
from alpha.cli.app.common import (
    DATA_DIR_ENV,
    DEFAULT_DATA_DIR,
    ERRORS,
    EXIT_INVALID,
    EXIT_NOT_FOUND,
    PROFILE_ENV,
    _add_analysis_options,
    _start_time,
    _utf8_stderr,
    _utf8_stdout,
    error,
)
from alpha.cli.app.data import (
    _backup,
    _check,
    _export_data,
    _model_status,
    _profile,
    _serve,
)
from alpha.cli.app.downloads import _get_map, _get_osm, _paths
from alpha.cli.app.elevation import _enrich, _get_tiles
from alpha.cli.app.explanation import _explain
from alpha.cli.app.scenarios import (
    _alternatives,
    _baseline,
    _export_plan,
    _progress,
    _scenarios,
)
from alpha.cli.app.stretches import _stretches
from alpha.cli.app.tracks import (
    _analyse_file,
    _compare,
    _delete,
    _edit,
    _import,
    _inspect,
    _list,
    _show,
)
from alpha.cli.app.trips import _trip
from alpha.cli.app.weather import _weather
from alpha.dem import (
    DATASETS,
    DEFAULT_DATASET,
)
from alpha.domain.analysis import ALGORITHM_VERSION
from alpha.domain.paths import PathParams
from alpha.domain.progress import ProgressParams
from alpha.domain.scenarios import (
    DEFAULT_SPEED_MULTIPLIERS,
    DIN_33466_STANDARD,
    SCENARIO_METHODS,
)
from alpha.domain.track import (
    Condition,
    Effort,
    ElevationSource,
    Equipment,
    TrackKind,
)
from alpha.explain import LANGUAGES, TOPICS
from alpha.llm import DEFAULT_MODEL
from alpha.modelling import EFFORT_SELECTIONS, BaselineParams
from alpha.persistence import SchemaMismatchError
from alpha.persistence.schema import SCHEMA_VERSION
from alpha.report.common import REPORT_FORMAT_VERSION


def main(
    argv: Sequence[str] | None = None,
    out: TextIO | None = None,
    err: TextIO | None = None,
) -> int:
    """Run one command. Results go to ``out`` (stdout), errors to ``err``
    (stderr, as JSON with ``--json``). A caller that passes only ``out`` (a
    test) gets the errors there too."""
    stream = out or _utf8_stdout()
    args = _parser().parse_args(argv)
    errors = err if err is not None else (None if out is not None else _utf8_stderr())
    token = ERRORS.set(
        None if errors is None else (errors, bool(getattr(args, "json", False)))
    )
    try:
        return _run(args, stream)
    finally:
        ERRORS.reset(token)


# Commands that may start a new data folder, or that read only the file given.
# Any other command on a folder that does not exist is a mistyped --data-dir,
# not an empty library (UX session 2026-12-27).
STARTS_DATA = frozenset(
    {
        "import",
        "serve",
        "profile",
        "get-tiles",
        "get-map",
        "get-osm",
        "backup",
        "inspect",
        "analyse",
        "model-status",
    }
)


def _run(args: argparse.Namespace, stream: TextIO) -> int:
    handler: Callable[[argparse.Namespace, TextIO], int] = args.handler
    # --data-dir is the base folder; the profile picks the folder inside it
    # (ADR-021). Terrain tiles stay shared in <base>/dem.
    args.base_dir = args.data_dir
    if args.command not in STARTS_DATA and not Path(args.base_dir).exists():
        error(
            stream,
            f"no ALPHA data in {args.base_dir}: check --data-dir (or "
            f"${DATA_DIR_ENV}), or import a file first",
        )
        return EXIT_NOT_FOUND
    if args.command != "profile":
        try:
            profile = open_profile(args.base_dir, args.profile)
        except ProfileError as exc:
            error(stream, f"{exc}")
            return EXIT_NOT_FOUND
        args.profile_info = profile
        args.data_dir = profile.data_dir
        args.dem_dir = profile.dem_dir
    try:
        return handler(args, stream)
    except SchemaMismatchError as exc:
        error(stream, f"{exc}")
        return EXIT_INVALID


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="alpha", description="ALPHA GPX analysis")
    parser.add_argument(
        "--version",
        action="version",
        version=(
            f"alpha-gpx {__version__} (algorithm {ALGORITHM_VERSION}, report "
            f"format {REPORT_FORMAT_VERSION}, database schema {SCHEMA_VERSION})"
        ),
        help="the package, algorithm, report format, and schema versions",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path(os.environ.get(DATA_DIR_ENV, DEFAULT_DATA_DIR)),
        help=f"database and stored GPX files (default: ${DATA_DIR_ENV} or "
        f"{DEFAULT_DATA_DIR.as_posix()})",
    )
    parser.add_argument(
        "--profile",
        default=os.environ.get(PROFILE_ENV, DEFAULT_PROFILE),
        help=f"local profile: a separate database inside the data directory "
        f"(default: ${PROFILE_ENV} or '{DEFAULT_PROFILE}'; see 'alpha profile')",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    def command(
        name: str, help_text: str, handler: Callable[[argparse.Namespace, TextIO], int]
    ) -> argparse.ArgumentParser:
        # No abbreviations: 'alpha show 1 --profile dev' must not be read as
        # --profile-bin-m.
        sub = commands.add_parser(
            name, help=help_text, description=help_text, allow_abbrev=False
        )
        sub.set_defaults(handler=handler)
        return sub

    sub = command(
        "inspect",
        "read a GPX or FIT file and report tracks and data quality",
        _inspect,
    )
    sub.add_argument("file", type=Path)

    sub = command(
        "analyse", "analyse a GPX or FIT file without storing it", _analyse_file
    )
    sub.add_argument("file", type=Path)
    _add_analysis_options(sub, elevation=False)

    sub = command(
        "import",
        "store GPX and FIT files and analyse them (folders: every *.gpx and "
        "*.fit inside; .zip: a Strava or Garmin data export)",
        _import,
    )
    sub.add_argument("files", type=Path, nargs="+", metavar="FILE_OR_FOLDER")

    command("list", "list stored tracks", _list)

    sub = command("show", "analysis of a stored track", _show)
    sub.add_argument("track_id", type=int)
    _add_analysis_options(sub)

    sub = command("compare", "compare stored track B against track A", _compare)
    sub.add_argument("track_a", type=int)
    sub.add_argument("track_b", type=int)
    _add_analysis_options(sub)

    sub = command(
        "edit",
        "correct kind or elevation source, link to a plan, or note the effort; "
        "several IDs: the same change for each",
        _edit,
    )
    sub.add_argument("track_ids", type=int, nargs="+", metavar="ID")
    sub.add_argument("--kind", choices=[k.value for k in TrackKind])
    sub.add_argument("--elevation-source", choices=[e.value for e in ElevationSource])
    link = sub.add_mutually_exclusive_group()
    link.add_argument(
        "--planned-track", type=int, metavar="ID", help="link to the planned route ID"
    )
    link.add_argument("--no-planned-track", action="store_true", help="remove the link")
    sub.add_argument(
        "--effort",
        choices=[*(e.value for e in Effort), "none"],
        help="how hard the activity was, in your judgement (none clears it)",
    )
    sub.add_argument(
        "--conditions",
        metavar="LIST",
        help="conditions you noted, comma-separated, from: "
        + ", ".join(c.value for c in Condition)
        + " (none clears them)",
    )
    sub.add_argument(
        "--equipment",
        metavar="LIST",
        help="equipment you used, comma-separated, from: "
        + ", ".join(e.value for e in Equipment)
        + " (none clears it)",
    )
    sub.add_argument(
        "--carried-kg",
        metavar="KG",
        help="weight you carried, in kg, e.g. 8.5 (none clears it)",
    )
    sub.add_argument(
        "--add-conditions",
        metavar="LIST",
        help="add these conditions and keep the others (for several activities)",
    )
    sub.add_argument(
        "--add-equipment",
        metavar="LIST",
        help="add this equipment and keep the rest (for several activities)",
    )
    sub.add_argument(
        "--return",
        dest="return_way",
        metavar="WAY",
        help="planned routes: the way back to the start: 'same' (the route "
        "reversed), the ID of another planned route, or 'none'",
    )

    sub = command(
        "scenarios",
        "estimated duration range (DIN 33466) next to observed times",
        _scenarios,
    )
    sub.add_argument("track_id", type=int)
    preset = DIN_33466_STANDARD
    sub.add_argument(
        "--horizontal-speed-km-h",
        type=float,
        help=f"default {preset.horizontal_speed_m_h / 1000:g} (DIN 33466 standard)",
    )
    sub.add_argument(
        "--ascent-rate-m-h",
        type=float,
        help=f"default {preset.ascent_rate_m_h:g} (DIN 33466 standard)",
    )
    sub.add_argument(
        "--descent-rate-m-h",
        type=float,
        help=f"default {preset.descent_rate_m_h:g} (DIN 33466 standard)",
    )
    sub.add_argument("--break-min", type=float, default=0.0, help="default 0")
    sub.add_argument("--delay-min", type=float, default=0.0, help="default 0")
    sub.add_argument(
        "--method",
        choices=sorted(SCENARIO_METHODS),
        default="din33466",
        help="duration method (ADR-046); only din33466 takes speeds or --personal",
    )
    sub.add_argument(
        "--start",
        metavar="HH:MM",
        type=_start_time,
        help="start time: adds estimated clock times, breaks spread along",
    )
    sub.add_argument(
        "--date",
        metavar="YYYY-MM-DD",
        type=date.fromisoformat,
        help="date for sunrise and sunset at the start (default today with --start)",
    )
    sub.add_argument(
        "--speed-multipliers",
        help="comma-separated, applied to all speeds (default "
        + ",".join(f"{k:g}" for k in DEFAULT_SPEED_MULTIPLIERS)
        + "; with --personal: your own 95 %% range)",
    )
    sub.add_argument(
        "--personal",
        action="store_true",
        help="use speeds fitted from your activities (see 'alpha baseline'); "
        "fails if none is fitted yet",
    )
    sub.add_argument(
        "--effort",
        choices=sorted(EFFORT_SELECTIONS),
        default=BaselineParams().effort,
        help="with --personal: which efforts the speeds are fitted on "
        "(default %(default)s)",
    )
    _add_analysis_options(sub)

    sub = command(
        "baseline",
        "personal speed multiplier on DIN 33466 from your activities (fitted)",
        _baseline,
    )
    sub.add_argument(
        "--min-routes",
        type=int,
        default=BaselineParams().min_groups,
        help="distinct routes needed before fitting model 1 (default %(default)s)",
    )
    sub.add_argument(
        "--min-routes-split",
        type=int,
        default=BaselineParams().split_min_groups,
        help="distinct routes needed before fitting model 2 (default %(default)s)",
    )
    sub.add_argument(
        "--effort",
        choices=sorted(EFFORT_SELECTIONS),
        default=BaselineParams().effort,
        help="which efforts to fit (default %(default)s: normal and not stated)",
    )
    _add_analysis_options(sub)

    sub = command(
        "progress",
        "your activities over time: speed factor, months, repeated routes, bests",
        _progress,
    )
    sub.add_argument(
        "--effort",
        choices=sorted(EFFORT_SELECTIONS),
        default=BaselineParams().effort,
        help="which efforts the fitted band uses (default %(default)s)",
    )
    sub.add_argument(
        "--min-climb-gain-m",
        type=float,
        default=ProgressParams().min_climb_gain_m,
        help="ascent a climb needs for 'fastest climb' (default %(default)s m)",
    )
    _add_analysis_options(sub)

    sub = command(
        "enrich",
        "add DEM elevation (OpenTopography) and compare it with the recorded one",
        _enrich,
    )
    target = sub.add_mutually_exclusive_group(required=True)
    target.add_argument("track_id", type=int, nargs="?")
    target.add_argument(
        "--all",
        action="store_true",
        help="every track without a profile for the dataset (all with --refresh)",
    )
    sub.add_argument(
        "--dataset",
        default=DEFAULT_DATASET,
        choices=sorted(DATASETS),
        help="DEM dataset",
    )
    sub.add_argument(
        "--refresh", action="store_true", help="sample again even if already stored"
    )
    sub.add_argument(
        "--offline",
        action="store_true",
        help="never download; only use stored profiles and cached tiles",
    )
    _add_analysis_options(sub, elevation=False)

    sub = command(
        "get-tiles",
        "download local DEM tiles listed in a metalink file (asks first)",
        _get_tiles,
    )
    sub.add_argument("metalink", type=Path, help="e.g. dgm1.meta4 from the provider")
    sub.add_argument(
        "--dataset",
        default="BY_DGM1",
        choices=sorted(k for k, d in DATASETS.items() if d.download_hosts),
        help="default %(default)s",
    )
    sub.add_argument(
        "--for-tracks",
        action="store_true",
        help="only tiles under stored tracks (smaller; tells the server which "
        "1 km squares your tracks cross)",
    )
    sub.add_argument("--yes", action="store_true", help="really download")

    sub = command(
        "get-map",
        "download an offline map around the stored tracks (asks first)",
        _get_map,
    )
    sub.add_argument(
        "--margin-km",
        type=float,
        default=DEFAULT_MARGIN_M / 1000,
        help="map around each track (default %(default)s km)",
    )
    sub.add_argument(
        "--max-zoom",
        type=int,
        default=DEFAULT_MAX_ZOOM,
        help="most detailed zoom (default %(default)s)",
    )
    sub.add_argument(
        "--max-mb",
        type=float,
        default=DEFAULT_MAX_MB,
        help="refuse larger downloads (default %(default)s MB)",
    )
    sub.add_argument("--yes", action="store_true", help="really download")

    sub = command(
        "get-osm",
        "download OpenStreetMap path data around the stored tracks (asks first)",
        _get_osm,
    )
    sub.add_argument(
        "--regions",
        default="",
        help="Geofabrik region ids, comma-separated (default: the smallest "
        "regions covering the tracks), as listed by Geofabrik",
    )
    sub.add_argument(
        "--max-mb",
        type=float,
        default=1000.0,
        help="refuse larger downloads (default %(default)s MB)",
    )
    sub.add_argument("--yes", action="store_true", help="really download")

    sub = command(
        "paths",
        "path type and surface along a stored track (OpenStreetMap, as mapped); "
        "with two IDs, B against A",
        _paths,
    )
    sub.add_argument(
        "track_ids",
        type=int,
        nargs="+",
        metavar="ID",
        help="one track, or A B (e.g. plan and activity)",
    )
    sub.add_argument(
        "--max-distance-m",
        type=float,
        default=PathParams().max_distance_m,
        help="match a way only this close (default %(default)s m)",
    )
    _add_analysis_options(sub)

    sub = command(
        "explain",
        "explain a result in plain language (templates; --llm: local model)",
        _explain,
    )
    sub.add_argument("topic", choices=sorted(TOPICS))
    sub.add_argument(
        "track_ids",
        type=int,
        nargs="*",
        metavar="ID",
        help="track, scenarios, elevation, paths: one track; comparison: A B",
    )
    sub.add_argument(
        "--llm",
        action="store_true",
        help="let the local Ollama model reword it (checked against the report)",
    )
    sub.add_argument("--model", default=DEFAULT_MODEL, help="default %(default)s")
    sub.add_argument(
        "--language",
        default="English",
        choices=LANGUAGES,
        help="with --llm (only languages the checks cover)",
    )
    sub.add_argument("--personal", action="store_true", help="scenarios: fitted speeds")
    sub.add_argument("--break-min", type=float, default=0.0, help="scenarios")
    sub.add_argument(
        "--dataset",
        default=DEFAULT_DATASET,
        choices=sorted(DATASETS),
        help="elevation (default %(default)s, as for enrich)",
    )
    sub.add_argument(
        "--effort",
        choices=sorted(EFFORT_SELECTIONS),
        default=BaselineParams().effort,
        help="baseline and --personal",
    )
    _add_analysis_options(sub)

    sub = command(
        "trip",
        "trips of several days: one planned route and/or activity per day (ADR-042)",
        _trip,
    )
    trip_actions = sub.add_subparsers(dest="trip_action", required=True)
    tp = trip_actions.add_parser("list", help="every trip")
    tp.add_argument("--json", action="store_true", help="print a JSON report")
    tp = trip_actions.add_parser("create", help="a new trip without days")
    tp.add_argument("name")
    tp.add_argument(
        "--first-date",
        metavar="YYYY-MM-DD",
        type=date.fromisoformat,
        help="date of day 1 (dates and daylight of every day)",
    )
    tp = trip_actions.add_parser(
        "show", help="every day and the totals, estimated with the same speeds"
    )
    tp.add_argument("trip_id", type=int)
    tp.add_argument(
        "--personal",
        action="store_true",
        help="your fitted speeds for every day (default: DIN 33466 standard)",
    )
    tp.add_argument(
        "--effort",
        choices=sorted(EFFORT_SELECTIONS),
        default=BaselineParams().effort,
        help="with --personal: which efforts the speeds are fitted on",
    )
    _add_analysis_options(tp)
    tp = trip_actions.add_parser("edit", help="rename, or set the first date")
    tp.add_argument("trip_id", type=int)
    tp.add_argument("--name")
    dates = tp.add_mutually_exclusive_group()
    dates.add_argument("--first-date", metavar="YYYY-MM-DD", type=date.fromisoformat)
    dates.add_argument("--clear-first-date", action="store_true")
    tp = trip_actions.add_parser(
        "delete", help="delete a trip (its tracks stay; needs --yes)"
    )
    tp.add_argument("trip_id", type=int)
    tp.add_argument("--yes", action="store_true", help="really delete")
    tp = trip_actions.add_parser(
        "add", help="add a day: a planned route, an activity, or both"
    )
    tp.add_argument("trip_id", type=int)
    tp.add_argument("--plan", type=int, metavar="ID", help="planned route")
    tp.add_argument("--activity", type=int, metavar="ID", help="activity")
    tp.add_argument("--start", metavar="HH:MM", type=_start_time)
    tp.add_argument(
        "--at", type=int, metavar="N", help="insert as day N (default: at the end)"
    )
    tp = trip_actions.add_parser("day", help="change one day")
    tp.add_argument("trip_id", type=int)
    tp.add_argument("position", type=int, metavar="DAY")
    plans = tp.add_mutually_exclusive_group()
    plans.add_argument("--plan", type=int, metavar="ID")
    plans.add_argument("--no-plan", action="store_true")
    activities = tp.add_mutually_exclusive_group()
    activities.add_argument("--activity", type=int, metavar="ID")
    activities.add_argument("--no-activity", action="store_true")
    starts = tp.add_mutually_exclusive_group()
    starts.add_argument("--start", metavar="HH:MM", type=_start_time)
    starts.add_argument("--no-start", action="store_true")
    tp = trip_actions.add_parser("move", help="move a day to another position")
    tp.add_argument("trip_id", type=int)
    tp.add_argument("position", type=int, metavar="DAY")
    tp.add_argument("--to", type=int, required=True, metavar="N")
    tp = trip_actions.add_parser("remove", help="remove a day (its tracks stay)")
    tp.add_argument("trip_id", type=int)
    tp.add_argument("position", type=int, metavar="DAY")

    sub = command("profile", "list or create local profiles (ADR-021)", _profile)
    actions = sub.add_subparsers(dest="profile_action", required=True)
    actions.add_parser("list", help="list profiles")
    create = actions.add_parser("create", help="create an empty profile")
    create.add_argument("name")
    create.add_argument(
        "--synthetic",
        action="store_true",
        help="for generated test hikes: its personal fits use them and are "
        "labelled synthetic",
    )

    sub = command("serve", "run the HTTP API and the local web page", _serve)
    sub.add_argument(
        "--host",
        default="127.0.0.1",
        help="default 127.0.0.1 (this computer only; the data is personal)",
    )
    sub.add_argument("--port", type=int, default=8000, help="default 8000")
    sub.add_argument(
        "--llm-model",
        default=DEFAULT_MODEL,
        help="local Ollama model for 'reword' on the page (default %(default)s)",
    )

    sub = command(
        "delete", "delete a stored GPX file and all its tracks (needs --yes)", _delete
    )
    sub.add_argument("track_id", type=int)
    sub.add_argument("--yes", action="store_true", help="really delete")

    sub = command(
        "alternatives",
        "two to four tracks side by side: size, steepness, estimated time, "
        "path types (not ranked)",
        _alternatives,
    )
    sub.add_argument("track_ids", type=int, nargs="+", metavar="ID")
    _add_analysis_options(sub)

    sub = command(
        "export-data",
        "write every track's values and the trip days (CSV) and reports (JSON) "
        "to a folder or a .zip; no coordinates",
        _export_data,
    )
    sub.add_argument(
        "--out",
        type=Path,
        required=True,
        help="a new folder, or a file ending in .zip",
    )
    sub.add_argument(
        "--force",
        action="store_true",
        help="replace an earlier export in that folder, or overwrite the .zip",
    )
    _add_analysis_options(sub, json=False)

    sub = command(
        "export-plan",
        "write a planned route as GPX with estimated moving times as waypoints "
        "(the file contains the route's coordinates)",
        _export_plan,
    )
    sub.add_argument("track_id", type=int)
    sub.add_argument("--out", type=Path, required=True, help="the GPX file to write")
    sub.add_argument(
        "--force", action="store_true", help="overwrite --out if it exists"
    )
    sub.add_argument(
        "--personal",
        action="store_true",
        help="times with speeds fitted from your activities (default: DIN 33466 "
        "standard); fails if none is fitted yet",
    )
    sub.add_argument(
        "--effort",
        choices=sorted(EFFORT_SELECTIONS),
        default=BaselineParams().effort,
        help="with --personal: which efforts the speeds are fitted on "
        "(default %(default)s)",
    )
    sub.add_argument(
        "--start",
        metavar="HH:MM",
        type=_start_time,
        help="start time: adds estimated clock times, breaks spread along",
    )
    sub.add_argument(
        "--break-min",
        type=float,
        default=0.0,
        help="with --start: minutes of breaks, spread along (default 0)",
    )
    _add_analysis_options(sub, json=False)

    sub = command(
        "model-status",
        "is the local Ollama server running with the explanation model?",
        _model_status,
    )
    sub.add_argument("--model", default=DEFAULT_MODEL)

    sub = command(
        "check",
        "what to check in the stored tracks: warnings, guessed kinds, likely "
        "duplicates, activities not noted yet",
        _check,
    )
    sub.add_argument("--json", action="store_true", help="print a JSON report")

    sub = command(
        "stretch",
        "a stretch of the profile: distance, ascent, gradient, and for an "
        "activity its time",
        _stretch,
    )
    sub.add_argument("track_id", type=int)
    sub.add_argument("--from-km", type=float, required=True, help="start (km)")
    sub.add_argument("--to-km", type=float, required=True, help="end (km)")
    sub.add_argument(
        "--save",
        metavar="NAME",
        help="save it as a named stretch, to compare every walk over it "
        "(alpha stretches show)",
    )
    _add_analysis_options(sub)

    sub = command(
        "stretches",
        "named stretches: every walk over a saved stretch, by date (ADR-053)",
        _stretches,
    )
    stretch_actions = sub.add_subparsers(dest="stretches_action", required=True)
    sp = stretch_actions.add_parser("list", help="every named stretch")
    sp.add_argument("--json", action="store_true", help="print a JSON report")
    sp = stretch_actions.add_parser(
        "show", help="every walk over the stretch, with its times, by date"
    )
    sp.add_argument("stretch_id", type=int)
    _add_analysis_options(sp)
    sp = stretch_actions.add_parser("rename", help="give a stretch another name")
    sp.add_argument("stretch_id", type=int)
    sp.add_argument("name")
    sp = stretch_actions.add_parser(
        "delete", help="delete a named stretch (the tracks stay; needs --yes)"
    )
    sp.add_argument("stretch_id", type=int)
    sp.add_argument("--yes", action="store_true", help="really delete")

    sub = command(
        "pacing",
        "where an activity's time went: pace by gradient band, and the first "
        "part against the last for its terrain",
        _pacing,
    )
    sub.add_argument("track_id", type=int)
    sub.add_argument(
        "--parts", type=int, default=3, help="equal stretches of distance (2-10)"
    )
    _add_analysis_options(sub)

    sub = command(
        "methods-along",
        "every duration method along a plan or an activity: where each "
        "reaches each full hour, and where they are far apart",
        _methods_along,
    )
    sub.add_argument("track_id", type=int)
    _add_analysis_options(sub)

    sub = command(
        "replay",
        "an activity's recorded clock along the way: time at every kilometre "
        "and the stops (the page replays it on the map)",
        _replay,
    )
    sub.add_argument("track_id", type=int)
    _add_analysis_options(sub)

    sub = command(
        "climbs",
        "each uphill climb of a track and every time the same climb was "
        "walked up, on any activity",
        _climbs,
    )
    sub.add_argument("track_id", type=int)
    _add_analysis_options(sub)

    sub = command(
        "same-line",
        "an activity and the walks of its line, stretch by stretch: where one "
        "took longer than another",
        _same_line,
    )
    sub.add_argument("track_id", type=int)
    sub.add_argument(
        "--stretches",
        type=int,
        default=5,
        help="equal stretches of the line's distance (2-20)",
    )
    _add_analysis_options(sub)

    sub = command(
        "suggest-plan",
        "which stored planned route an activity seems to have followed "
        "(nothing is linked)",
        _suggest_plan,
    )
    sub.add_argument("track_id", type=int)
    sub.add_argument("--json", action="store_true", help="print a JSON report")

    sub = command(
        "suggest-activities",
        "which stored activities seem to have followed a planned route "
        "(nothing is linked)",
        _suggest_activities,
    )
    sub.add_argument("plan_id", type=int)
    sub.add_argument("--json", action="store_true", help="print a JSON report")

    sub = command(
        "backup",
        "copy the database and original GPX files of this profile into its "
        "backups/ folder; --list, --restore NAME --yes",
        _backup,
    )
    action = sub.add_mutually_exclusive_group()
    action.add_argument("--list", action="store_true", help="list the backups")
    action.add_argument("--restore", metavar="NAME", help="restore this backup")
    sub.add_argument("--all", action="store_true", help="every profile")
    sub.add_argument("--yes", action="store_true", help="really restore")

    sub = command(
        "weather",
        "weather of a past activity from the Open-Meteo archive (asks first)",
        _weather,
    )
    sub.add_argument("track_id", type=int)
    sub.add_argument(
        "--yes",
        action="store_true",
        help="really look it up (sends a location on a 0.1 degree grid and the dates)",
    )
    sub.add_argument(
        "--refresh", action="store_true", help="look it up again although stored"
    )
    sub.add_argument("--json", action="store_true", help="print a JSON report")
    return parser
