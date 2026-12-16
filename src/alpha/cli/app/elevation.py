"""Commands for terrain-model elevation: enrich and get-tiles."""

import argparse
from typing import TextIO

from alpha.application.elevation import (
    enrich_all,
    enrich_track,
    get_tiles,
    plan_tiles,
)
from alpha.application.tracks import (
    Workspace,
)
from alpha.cli import render
from alpha.cli.app.common import (
    EXIT_BAD_PARAMS,
    EXIT_INVALID,
    EXIT_OK,
    EXIT_READ_ERROR,
    EXIT_UNAVAILABLE,
    _params,
    _read,
    _with_workspace,
)
from alpha.cli.config import opentopography_api_key
from alpha.dem import (
    DemDownloadError,
    DemUnavailableError,
    MetalinkError,
    open_dem,
)
from alpha.report import (
    elevation_check_report,
    stored_track_ref,
    to_json,
)


def _enrich(args: argparse.Namespace, out: TextIO) -> int:
    if args.all and args.json:
        print("error: --json reports one track; use it without --all", file=out)
        return EXIT_BAD_PARAMS
    try:
        params = _params(args)
    except ValueError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_BAD_PARAMS
    key = None if args.offline else opentopography_api_key()
    provider = open_dem(args.dem_dir, args.dataset, key)

    def action(ws: Workspace) -> int:
        if args.all:
            batch = enrich_all(ws, provider, refresh=args.refresh, params=params)
            render.enrich_batch(batch, out)
            return EXIT_UNAVAILABLE if batch.failed else EXIT_OK
        try:
            view = enrich_track(
                ws, args.track_id, provider, refresh=args.refresh, params=params
            )
        except (DemUnavailableError, DemDownloadError) as exc:
            print(f"error: {exc}", file=out)
            return EXIT_UNAVAILABLE
        if args.json:
            r = view.record
            ref = stored_track_ref(r.id, r.source_filename, r.planned_track_id)
            out.write(to_json(elevation_check_report(ref, view)))
            return EXIT_OK
        render.elevation(view, out)
        return EXIT_OK

    return _with_workspace(args, out, action)


def _get_tiles(args: argparse.Namespace, out: TextIO) -> int:
    data = _read(args.metalink, out)
    if data is None:
        return EXIT_READ_ERROR

    def action(ws: Workspace) -> int:
        try:
            plan = plan_tiles(
                ws,
                args.dem_dir,
                data,
                args.dataset,
                for_tracks=args.for_tracks,
            )
        except MetalinkError as exc:
            print(f"error: {exc}", file=out)
            return EXIT_INVALID
        render.tile_plan(plan, out)
        if plan.to_download == 0:
            return EXIT_OK
        if not args.yes:
            print("Nothing downloaded yet. Repeat with --yes to download.", file=out)
            return EXIT_OK

        def progress(i: int, n: int, name: str) -> None:
            print(f"  [{i}/{n}] {name}", file=out, flush=True)

        try:
            result = get_tiles(plan, progress=progress)
        except (DemDownloadError, MetalinkError) as exc:
            print(f"error: {exc}", file=out)
            return EXIT_UNAVAILABLE
        print(
            f"Downloaded {len(result.downloaded)} tile(s) to {plan.directory}. "
            f"Next: alpha enrich --all --dataset {plan.dataset.id}",
            file=out,
        )
        return EXIT_OK

    return _with_workspace(args, out, action)
