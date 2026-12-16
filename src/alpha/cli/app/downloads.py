"""Commands for the offline map, OpenStreetMap, and path type and surface."""

import argparse
from datetime import date
from pathlib import Path
from typing import TextIO

from alpha.application.basemap import BasemapResult, fetch_basemap, offline_plan
from alpha.application.paths import (
    OsmDataMissingError,
    OsmResult,
    fetch_osm,
    offline_osm_plan,
    path_comparison,
    path_view,
)
from alpha.application.tracks import (
    Workspace,
)
from alpha.basemap import ExtractError, latest_build
from alpha.basemap import ranges as build_ranges
from alpha.cli import render
from alpha.cli.app.common import (
    EXIT_BAD_PARAMS,
    EXIT_INVALID,
    EXIT_OK,
    EXIT_UNAVAILABLE,
    _params,
    _with_workspace,
)
from alpha.domain.analysis import AnalysisParams
from alpha.domain.paths import PathParams
from alpha.osm import OsmDownloadError
from alpha.osm import download as osm_download
from alpha.osm import fetch_index as osm_index
from alpha.osm import file_size as osm_file_size
from alpha.report import (
    path_comparison_report,
    path_report,
    stored_track_ref,
    to_json,
)


def _get_osm(args: argparse.Namespace, out: TextIO) -> int:
    plan = offline_osm_plan(args.base_dir)
    render.osm_plan(plan, out)
    if not plan.boxes:
        print("No stored tracks: import some first.", file=out)
        return EXIT_OK
    if not args.yes:
        print("Nothing contacted or downloaded yet. Repeat with --yes.", file=out)
        return EXIT_OK

    def on_plan(result: OsmResult) -> None:
        render.osm_download(result, args.max_mb, out)

    def download(url: str, directory: Path) -> tuple[Path, str]:
        name = url.rsplit("/", 1)[-1]
        print(f"  downloading {name} ...", file=out, flush=True)
        return osm_download(url, directory)

    try:
        result = fetch_osm(
            args.base_dir,
            plan,
            osm_index,
            osm_file_size,
            download,
            int(args.max_mb * 1e6),
            tuple(r for r in args.regions.split(",") if r),
            on_plan,
        )
    except ValueError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_BAD_PARAMS
    except OsmDownloadError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_UNAVAILABLE
    if not result.downloaded:
        print(
            f"Not downloaded: larger than --max-mb {args.max_mb:g}. Name smaller "
            "regions with --regions, or raise --max-mb.",
            file=out,
        )
        return EXIT_INVALID
    print(
        f"Kept {result.ways} mapped ways ({result.segments} segments) near your "
        "tracks. Next: alpha paths ID",
        file=out,
    )
    return EXIT_OK


def _paths(args: argparse.Namespace, out: TextIO) -> int:
    if len(args.track_ids) > 2:
        print("error: 'paths' takes one track ID, or two (A B)", file=out)
        return EXIT_BAD_PARAMS
    try:
        params = _params(args)
        path_params = PathParams(max_distance_m=args.max_distance_m)
    except ValueError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_BAD_PARAMS
    if len(args.track_ids) == 2:
        return _paths_comparison(args, params, path_params, out)

    def action(ws: Workspace) -> int:
        try:
            view = path_view(ws, args.base_dir, args.track_ids[0], params, path_params)
        except OsmDataMissingError as exc:
            print(f"error: {exc}", file=out)
            return EXIT_UNAVAILABLE
        if args.json:
            r = view.record
            out.write(
                to_json(
                    path_report(
                        stored_track_ref(r.id, r.source_filename, r.planned_track_id),
                        view,
                    )
                )
            )
        else:
            render.paths(view, out)
        return EXIT_OK

    return _with_workspace(args, out, action)


def _paths_comparison(
    args: argparse.Namespace,
    params: AnalysisParams,
    path_params: PathParams,
    out: TextIO,
) -> int:
    a, b = args.track_ids

    def action(ws: Workspace) -> int:
        try:
            view = path_comparison(ws, args.base_dir, a, b, params, path_params)
        except OsmDataMissingError as exc:
            print(f"error: {exc}", file=out)
            return EXIT_UNAVAILABLE
        if args.json:
            ra, rb = view.a.record, view.b.record
            out.write(
                to_json(
                    path_comparison_report(
                        stored_track_ref(
                            ra.id, ra.source_filename, ra.planned_track_id
                        ),
                        stored_track_ref(
                            rb.id, rb.source_filename, rb.planned_track_id
                        ),
                        view,
                    )
                )
            )
        else:
            render.path_comparison(view, out)
        return EXIT_OK

    return _with_workspace(args, out, action)


def _get_map(args: argparse.Namespace, out: TextIO) -> int:
    try:
        offline = offline_plan(args.base_dir, args.margin_km * 1000, args.max_zoom)
    except ValueError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_BAD_PARAMS
    render.map_plan(offline, out)
    if not offline.boxes:
        print("No stored tracks: import some first.", file=out)
        return EXIT_OK
    if not args.yes:
        print("Nothing contacted or downloaded yet. Repeat with --yes.", file=out)
        return EXIT_OK

    def on_plan(p: BasemapResult) -> None:
        render.map_download(p, args.max_mb, out)

    def progress(done: int, total: int) -> None:
        print(f"  {done / 1e6:6.1f} / {total / 1e6:.1f} MB", file=out, flush=True)

    try:
        result = fetch_basemap(
            args.base_dir,
            offline,
            date.today(),
            latest_build,
            build_ranges,
            int(args.max_mb * 1e6),
            on_plan,
            progress,
        )
    except ExtractError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_UNAVAILABLE
    if result.path is None:
        print(
            f"Not downloaded: larger than --max-mb {args.max_mb:g}. Use a smaller "
            "--margin-km or --max-zoom, or a higher --max-mb.",
            file=out,
        )
        return EXIT_INVALID
    print(f"Wrote {result.path}. Reload the page to see the map.", file=out)
    return EXIT_OK
