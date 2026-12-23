"""Commands for named stretches (Phase 23.3, ADR-053)."""

import argparse
from typing import TextIO

from alpha.application.named_stretches import (
    NamedStretchNotFoundError,
    delete_named_stretch,
    get_named_stretch,
    list_named_stretches,
    rename_named_stretch,
    walks_over,
)
from alpha.application.tracks import Workspace
from alpha.cli import render
from alpha.cli.app.common import (
    EXIT_BAD_PARAMS,
    EXIT_NOT_FOUND,
    EXIT_OK,
    _params,
    _with_workspace,
)
from alpha.report import (
    named_stretch_walks_report,
    named_stretches_report,
    to_json,
)


def _stretches(args: argparse.Namespace, out: TextIO) -> int:
    a = args.stretches_action
    params = None
    if a == "show":
        try:
            params = _params(args)
        except ValueError as exc:
            print(f"error: {exc}", file=out)
            return EXIT_BAD_PARAMS

    def action(ws: Workspace) -> int:
        if a == "list":
            stretches = list_named_stretches(ws)
            if args.json:
                out.write(to_json(named_stretches_report(stretches)))
            else:
                render.named_stretch_list(stretches, out)
        elif a == "show":
            view = walks_over(ws, args.stretch_id, params)
            if args.json:
                out.write(to_json(named_stretch_walks_report(view)))
            else:
                render.stretch_walks(view, out)
        elif a == "rename":
            renamed = rename_named_stretch(ws, args.stretch_id, args.name)
            print(render.named_stretch_line(renamed), file=out)
        elif not args.yes:
            s = get_named_stretch(ws, args.stretch_id)
            print(
                f'Would delete named stretch #{s.id} "{s.name}"; the tracks stay. '
                "Add --yes to delete it.",
                file=out,
            )
        else:
            delete_named_stretch(ws, args.stretch_id)
            print(
                f"Deleted named stretch #{args.stretch_id}; the tracks stay.", file=out
            )
        return EXIT_OK

    try:
        return _with_workspace(args, out, action)
    except NamedStretchNotFoundError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_NOT_FOUND
