"""Commands for a stretch, pacing, the methods along a hike, climbs, walks of the
same line, and suggestions."""

import argparse
from typing import TextIO

from alpha.application.climbs import climbs_of
from alpha.application.methods_along import methods_along_of
from alpha.application.named_stretches import save_named_stretch
from alpha.application.pacing import pacing_of
from alpha.application.plans import suggest_activities, suggest_plans
from alpha.application.replay import replay_of
from alpha.application.same_line import same_line_of
from alpha.application.stretch import StretchError, stretch_of
from alpha.application.tracks import (
    Workspace,
)
from alpha.cli import render
from alpha.cli.app.common import EXIT_BAD_PARAMS, EXIT_OK, _params, _with_workspace
from alpha.domain.line_comparison import LineComparisonParams
from alpha.domain.pacing import PacingParams
from alpha.report import (
    activity_suggestions_report,
    climbs_report,
    methods_along_report,
    named_stretch_item,
    pacing_report,
    plan_suggestions_report,
    replay_report,
    same_line_report,
    stretch_report,
    to_json,
)


def _pacing(args: argparse.Namespace, out: TextIO) -> int:
    try:
        params = _params(args)
        pacing_params = PacingParams(parts=args.parts)
    except ValueError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_BAD_PARAMS

    def action(ws: Workspace) -> int:
        view = pacing_of(ws, args.track_id, params, pacing_params)
        if args.json:
            out.write(to_json(pacing_report(view)))
        else:
            render.pacing(view, out)
        return EXIT_OK

    return _with_workspace(args, out, action)


def _methods_along(args: argparse.Namespace, out: TextIO) -> int:
    try:
        params = _params(args)
    except ValueError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_BAD_PARAMS

    def action(ws: Workspace) -> int:
        view = methods_along_of(ws, args.track_id, params)
        if args.json:
            out.write(to_json(methods_along_report(view)))
        else:
            render.methods_along(view, out)
        return EXIT_OK

    return _with_workspace(args, out, action)


def _replay(args: argparse.Namespace, out: TextIO) -> int:
    try:
        params = _params(args)
    except ValueError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_BAD_PARAMS

    def action(ws: Workspace) -> int:
        view = replay_of(ws, args.track_id, params)
        if args.json:
            out.write(to_json(replay_report(view)))
        else:
            render.replay(view, out)
        return EXIT_OK

    return _with_workspace(args, out, action)


def _stretch(args: argparse.Namespace, out: TextIO) -> int:
    try:
        params = _params(args)
    except ValueError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_BAD_PARAMS

    def action(ws: Workspace) -> int:
        try:
            view = stretch_of(
                ws, args.track_id, args.from_km * 1000, args.to_km * 1000, params
            )
        except StretchError as exc:
            print(f"error: {exc}", file=out)
            return EXIT_BAD_PARAMS
        saved = None
        if args.save is not None:
            try:
                saved = save_named_stretch(
                    ws,
                    args.track_id,
                    args.from_km * 1000,
                    args.to_km * 1000,
                    args.save,
                    params,
                )
            except StretchError as exc:
                print(f"error: {exc}", file=out)
                return EXIT_BAD_PARAMS
        if args.json:
            report = stretch_report(view)
            if saved is not None:
                report["saved_as"] = named_stretch_item(saved)
            out.write(to_json(report))
        else:
            render.stretch(view, out)
            if saved is not None:
                print(f"Saved as {render.named_stretch_line(saved)}", file=out)
        return EXIT_OK

    return _with_workspace(args, out, action)


def _climbs(args: argparse.Namespace, out: TextIO) -> int:
    try:
        params = _params(args)
    except ValueError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_BAD_PARAMS

    def action(ws: Workspace) -> int:
        view = climbs_of(ws, args.track_id, params)
        if args.json:
            out.write(to_json(climbs_report(view)))
        else:
            render.climbs(view, out)
        return EXIT_OK

    return _with_workspace(args, out, action)


def _same_line(args: argparse.Namespace, out: TextIO) -> int:
    try:
        params = _params(args)
        line_params = LineComparisonParams(stretches=args.stretches)
    except ValueError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_BAD_PARAMS

    def action(ws: Workspace) -> int:
        view = same_line_of(ws, args.track_id, params, line_params)
        if args.json:
            out.write(to_json(same_line_report(view)))
        else:
            render.same_line(view, out)
        return EXIT_OK

    return _with_workspace(args, out, action)


def _suggest_plan(args: argparse.Namespace, out: TextIO) -> int:
    def action(ws: Workspace) -> int:
        view = suggest_plans(ws, args.track_id)
        if args.json:
            out.write(to_json(plan_suggestions_report(view)))
        else:
            render.plan_suggestions(view, out)
        return EXIT_OK

    return _with_workspace(args, out, action)


def _suggest_activities(args: argparse.Namespace, out: TextIO) -> int:
    def action(ws: Workspace) -> int:
        view = suggest_activities(ws, args.plan_id)
        if args.json:
            out.write(to_json(activity_suggestions_report(view)))
        else:
            render.activity_suggestions(view, out)
        return EXIT_OK

    return _with_workspace(args, out, action)
