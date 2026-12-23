"""Commands for files and stored tracks: inspect, analyse, import, list, show,
compare, edit, delete.
"""

import argparse
from pathlib import Path
from typing import Any, TextIO

from alpha.application.archive import ArchiveError, import_archive
from alpha.application.scenarios import (
    plan_against_activity,
)
from alpha.application.tracks import (
    LikelyDuplicate,
    Workspace,
    compare_tracks,
    delete_source_of_track,
    edit_track,
    edit_tracks,
    import_file,
    list_tracks,
    show_track,
)
from alpha.cli import render
from alpha.cli.app.common import (
    EXIT_BAD_PARAMS,
    EXIT_OK,
    EXIT_READ_ERROR,
    _load,
    _params,
    _read,
    _with_workspace,
)
from alpha.domain.analysis import AnalysisParams, analyse
from alpha.domain.track import (
    Condition,
    Effort,
    ElevationSource,
    Equipment,
    ReturnWay,
    TrackKind,
)
from alpha.gpx.reader import GpxReadError
from alpha.report import (
    comparison_report,
    file_report,
    stored_track_ref,
    stored_track_report,
    to_json,
)

# --- file commands (nothing stored) -----------------------------------------------


def _inspect(args: argparse.Namespace, out: TextIO) -> int:
    loaded = _load(args.file, out)
    if loaded is None:
        return EXIT_READ_ERROR
    data, doc = loaded
    render.file_header(args.file.name, data, doc, out)
    for source in doc.tracks:
        render.inspected_track(source, out)
    return EXIT_OK


def _analyse_file(args: argparse.Namespace, out: TextIO) -> int:
    try:
        params = _params(args)
    except ValueError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_BAD_PARAMS
    loaded = _load(args.file, out)
    if loaded is None:
        return EXIT_READ_ERROR
    data, doc = loaded
    results = [(source, analyse(source.track, params)) for source in doc.tracks]
    if args.json:
        out.write(to_json(file_report(args.file.name, data, doc, results)))
        return EXIT_OK
    render.file_header(args.file.name, data, doc, out)
    for source, a in results:
        render.track_title(
            f"Track {source.element}[{source.index_in_element}]", source.track, out
        )
        render.analysis(a, source.read_warnings, out)
    return EXIT_OK


def _gpx_files(paths: list[Path]) -> list[Path]:
    """Files as given; folders: every *.gpx and *.fit inside (recursively,
    sorted)."""
    found: list[Path] = []
    for path in paths:
        if path.is_dir():
            found += sorted(
                p
                for p in path.rglob("*")
                if p.is_file() and p.suffix.lower() in (".gpx", ".fit")
            )
        else:
            found.append(path)
    return found


def _import(args: argparse.Namespace, out: TextIO) -> int:
    archives = [p for p in args.files if p.is_file() and p.suffix.lower() == ".zip"]
    files = _gpx_files([p for p in args.files if p not in archives])
    if not files and not archives:
        print("No GPX or FIT files found.", file=out)
        return EXIT_READ_ERROR

    def action(ws: Workspace) -> int:
        status = EXIT_OK
        new = known = failed = 0
        duplicates: list[LikelyDuplicate] = []
        for path in files:
            data = _read(path, out)
            if data is None:
                status = EXIT_READ_ERROR
                failed += 1
                continue
            try:
                outcome = import_file(ws, path.name, data)
            except GpxReadError as exc:
                print(f"error: {path.name}: {exc.code}: {exc.message}", file=out)
                status = EXIT_READ_ERROR
                failed += 1
                continue
            verb = "imported" if outcome.created else "already imported"
            new, known = new + outcome.created, known + (not outcome.created)
            print(f"{path.name}: {verb}", file=out)
            for record in outcome.tracks:
                print(f"  {render.record_line(record)}", file=out)
                if record.id in outcome.too_few_points:
                    print(
                        f"  warning: #{record.id} has fewer than 2 points: distance, "
                        "ascent, and times cannot be measured",
                        file=out,
                    )
            duplicates += outcome.likely_duplicates
        if files:
            render.import_summary(len(files), new, known, failed, duplicates, out)
        for path in archives:
            try:
                result = import_archive(ws, path)
            except ArchiveError as exc:
                print(f"error: {exc}", file=out)
                status = EXIT_READ_ERROR
                continue
            render.archive_summary(path.name, result, out)
            if result.failed:
                status = EXIT_READ_ERROR
        print(f"data directory: {args.data_dir}", file=out)
        return status

    return _with_workspace(args, out, action)


def _list(args: argparse.Namespace, out: TextIO) -> int:
    def action(ws: Workspace) -> int:
        render.track_list(list_tracks(ws), out)
        return EXIT_OK

    return _with_workspace(args, out, action)


def _show(args: argparse.Namespace, out: TextIO) -> int:
    try:
        params = _params(args)
    except ValueError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_BAD_PARAMS

    def action(ws: Workspace) -> int:
        view = show_track(ws, args.track_id, params)
        r = view.record
        if args.json:
            out.write(to_json(stored_track_report(view)))
            return EXIT_OK
        render.track_title(f"#{r.id}", view.track, out)
        print(f"  from {r.source_filename}", end="", file=out)
        if r.planned_track_id:
            print(f", follows plan #{r.planned_track_id}", end="", file=out)
        print(file=out)
        render.analysis(view.analysis, r.read_warnings, out, view.dem)
        render.route(view.route, r.id, out)
        return EXIT_OK

    return _with_workspace(args, out, action)


def _comparison_json(
    ws: Workspace, a: int, b: int, params: AnalysisParams
) -> dict[str, Any]:
    c = compare_tracks(ws, a, b, params)
    return comparison_report(
        stored_track_ref(c.a.id, c.a.source_filename, c.a.planned_track_id),
        stored_track_ref(c.b.id, c.b.source_filename, c.b.planned_track_id),
        c.result,
        c.dem_a,
        c.dem_b,
        plan_against_activity(ws, a, b, params),
    )


def _compare(args: argparse.Namespace, out: TextIO) -> int:
    try:
        params = _params(args)
    except ValueError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_BAD_PARAMS

    def action(ws: Workspace) -> int:
        if args.json:
            out.write(to_json(_comparison_json(ws, args.track_a, args.track_b, params)))
            return EXIT_OK
        c = compare_tracks(ws, args.track_a, args.track_b, params)
        render.comparison(c, out)
        render.plan_against_activity(
            plan_against_activity(ws, args.track_a, args.track_b, params), out
        )
        return EXIT_OK

    return _with_workspace(args, out, action)


def _tag_list[T: (Condition, Equipment)](
    value: str | None, kind: type[T]
) -> list[T] | None:
    """'wet,mud' -> [wet, mud]; 'none' -> [] (clear); None -> None (keep)."""
    if value is None:
        return None
    if value.strip().lower() == "none":
        return []
    allowed = {k.value: k for k in kind}
    out = []
    for part in (p.strip().lower() for p in value.split(",")):
        if part not in allowed:
            raise ValueError(f"'{part}' is not one of: {', '.join(allowed)}")
        out.append(allowed[part])
    return out


def _edit(args: argparse.Namespace, out: TextIO) -> int:
    if not (
        args.kind
        or args.elevation_source
        or args.planned_track
        or args.no_planned_track
        or args.effort
        or args.conditions
        or args.equipment
        or args.add_conditions
        or args.add_equipment
        or args.return_way
        or args.carried_kg
    ):
        print("error: nothing to change; see alpha edit --help", file=out)
        return EXIT_BAD_PARAMS
    load = (args.carried_kg or "").strip().lower()
    clear_carried = load == "none"
    try:
        carried_kg = float(load) if load and not clear_carried else None
    except ValueError:
        print(
            f"error: --carried-kg takes a weight in kg or 'none', not {load!r}",
            file=out,
        )
        return EXIT_BAD_PARAMS
    way = (args.return_way or "").strip().lower()
    return_track = int(way) if way.isdigit() else None
    if way and way not in ("same", "none") and return_track is None:
        print(
            f"error: --return takes 'same', 'none', or a track ID, not {way!r}",
            file=out,
        )
        return EXIT_BAD_PARAMS
    try:
        conditions = _tag_list(args.conditions, Condition)
        equipment = _tag_list(args.equipment, Equipment)
        add_conditions = _tag_list(args.add_conditions, Condition) or []
        add_equipment = _tag_list(args.add_equipment, Equipment) or []
    except ValueError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_BAD_PARAMS
    single_only = (
        args.elevation_source
        or args.planned_track
        or args.no_planned_track
        or args.return_way
    )
    if len(args.track_ids) > 1 and single_only:
        print(
            "error: elevation source, plan links, and the way back are set one "
            "track at a time",
            file=out,
        )
        return EXIT_BAD_PARAMS

    def action(ws: Workspace) -> int:
        if len(args.track_ids) > 1 or add_conditions or add_equipment:
            for edited in edit_tracks(
                ws,
                args.track_ids,
                kind=TrackKind(args.kind) if args.kind else None,
                effort=Effort(args.effort)
                if args.effort not in (None, "none")
                else None,
                clear_effort=args.effort == "none",
                conditions=conditions,
                equipment=equipment,
                add_conditions=add_conditions,
                add_equipment=add_equipment,
                carried_kg=carried_kg,
                clear_carried_kg=clear_carried,
            ):
                print(render.record_line(edited), file=out)
            return EXIT_OK
        record = edit_track(
            ws,
            args.track_ids[0],
            kind=TrackKind(args.kind) if args.kind else None,
            elevation_source=(
                ElevationSource(args.elevation_source)
                if args.elevation_source
                else None
            ),
            planned_track_id=args.planned_track,
            clear_planned_track=args.no_planned_track,
            effort=Effort(args.effort) if args.effort not in (None, "none") else None,
            clear_effort=args.effort == "none",
            conditions=conditions,
            equipment=equipment,
            return_way=(
                ReturnWay.PLAN
                if return_track is not None
                else ReturnWay.SAME
                if way == "same"
                else None
            ),
            return_track_id=return_track,
            clear_return=way == "none",
            carried_kg=carried_kg,
            clear_carried_kg=clear_carried,
        )
        link = (
            f", follows plan #{record.planned_track_id}"
            if record.planned_track_id
            else ""
        )
        print(
            f"{render.record_line(record)}\n  elevation source "
            f"{record.elevation_source} ({record.elevation_source_inferred_by}){link}",
            file=out,
        )
        if record.return_way is ReturnWay.SAME:
            print("  there and back: the same way back to the start", file=out)
        elif record.return_way is ReturnWay.PLAN:
            print(f"  way back: planned route #{record.return_track_id}", file=out)
        return EXIT_OK

    return _with_workspace(args, out, action)


def _delete(args: argparse.Namespace, out: TextIO) -> int:
    def action(ws: Workspace) -> int:
        plan = delete_source_of_track(ws, args.track_id, confirm=args.yes)
        verb = "Deleted" if plan.deleted else "Would delete"
        print(
            f"{verb} {plan.source_filename} with {len(plan.tracks)} track(s):", file=out
        )
        for record in plan.tracks:
            print(f"  {render.record_line(record)}", file=out)
        if not plan.deleted:
            print("Nothing deleted. Repeat with --yes to delete.", file=out)
        return EXIT_OK

    return _with_workspace(args, out, action)
