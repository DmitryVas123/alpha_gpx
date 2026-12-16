"""Commands for duration scenarios, alternatives, the plan export, the
baseline, and progress.
"""

import argparse
from pathlib import Path
from typing import TextIO

from alpha.application.alternatives import compare_alternatives
from alpha.application.baseline import BaselineNotFittedError, personal_baseline
from alpha.application.daylight import daylight_at_start
from alpha.application.export import export_plan
from alpha.application.progress import progress
from alpha.application.scenarios import (
    estimate_duration,
    estimate_personal,
)
from alpha.application.tracks import (
    Workspace,
)
from alpha.cli import render
from alpha.cli.app.common import (
    EXIT_BAD_PARAMS,
    EXIT_INVALID,
    EXIT_OK,
    _params,
    _with_workspace,
)
from alpha.domain.progress import ProgressParams
from alpha.domain.scenarios import (
    DEFAULT_SPEED_MULTIPLIERS,
    DinAssumptions,
    ScenarioInputError,
    din_assumptions,
)
from alpha.modelling import BaselineParams
from alpha.report import (
    alternatives_report,
    baseline_report,
    progress_report,
    scenario_report,
    stored_track_ref,
    to_json,
)


def _alternatives(args: argparse.Namespace, out: TextIO) -> int:
    try:
        params = _params(args)
    except ValueError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_BAD_PARAMS

    def action(ws: Workspace) -> int:
        result = compare_alternatives(ws, args.base_dir, args.track_ids, params)
        if args.json:
            out.write(to_json(alternatives_report(result)))
        else:
            render.alternatives(result, out)
        return EXIT_OK

    return _with_workspace(args, out, action)


def _export_plan(args: argparse.Namespace, out: TextIO) -> int:
    try:
        params = _params(args)
    except ValueError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_BAD_PARAMS
    target: Path = args.out
    if target.exists() and not args.force:
        print(f"error: {target} exists; add --force to overwrite it", file=out)
        return EXIT_BAD_PARAMS

    def action(ws: Workspace) -> int:
        try:
            result = export_plan(
                ws,
                args.track_id,
                params,
                personal=args.personal,
                baseline_params=BaselineParams(effort=args.effort),
                start_s=args.start,
                break_s=max(0.0, args.break_min) * 60,
            )
        except (ScenarioInputError, BaselineNotFittedError) as exc:
            print(f"error: track {args.track_id}: {exc}", file=out)
            return EXIT_INVALID
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(result.gpx)
        except OSError as exc:
            print(f"error: cannot write {target}: {exc.strerror}", file=out)
            return EXIT_INVALID
        render.plan_export(result, target, out)
        return EXIT_OK

    return _with_workspace(args, out, action)


def _assumptions(args: argparse.Namespace) -> DinAssumptions:
    return din_assumptions(
        horizontal_speed_m_h=(
            None
            if args.horizontal_speed_km_h is None
            else args.horizontal_speed_km_h * 1000
        ),
        ascent_rate_m_h=args.ascent_rate_m_h,
        descent_rate_m_h=args.descent_rate_m_h,
        break_s=args.break_min * 60,
        delay_s=args.delay_min * 60,
    )


def _multipliers(text: str) -> tuple[float, ...]:
    try:
        values = tuple(float(part) for part in text.split(",") if part.strip())
    except ValueError as exc:
        raise ValueError(f"invalid --speed-multipliers {text!r}") from exc
    if not values or any(v <= 0 for v in values):
        raise ValueError("--speed-multipliers must be positive numbers")
    return values


def _scenarios(args: argparse.Namespace, out: TextIO) -> int:
    speeds_given = any(
        v is not None
        for v in (
            args.horizontal_speed_km_h,
            args.ascent_rate_m_h,
            args.descent_rate_m_h,
        )
    )
    if args.personal and speeds_given:
        print("error: --personal uses fitted speeds; omit the speed options", file=out)
        return EXIT_BAD_PARAMS
    if args.method != "din33466" and (args.personal or speeds_given):
        print(
            f"error: {args.method} uses its own published speeds; set speeds or "
            "--personal only with din33466",
            file=out,
        )
        return EXIT_BAD_PARAMS
    try:
        params = _params(args)
        assumptions = _assumptions(args)
        multipliers = (
            _multipliers(args.speed_multipliers)
            if args.speed_multipliers is not None
            else None
        )
        baseline_params = BaselineParams(effort=args.effort)
    except ValueError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_BAD_PARAMS

    def action(ws: Workspace) -> int:
        try:
            if args.personal:
                view = estimate_personal(
                    ws,
                    args.track_id,
                    params,
                    baseline_params,
                    break_s=assumptions.break_s,
                    delay_s=assumptions.delay_s,
                    speed_multipliers=multipliers,
                )
            else:
                view = estimate_duration(
                    ws,
                    args.track_id,
                    assumptions,
                    multipliers or DEFAULT_SPEED_MULTIPLIERS,
                    params,
                    method=args.method,
                )
        except ScenarioInputError as exc:
            print(f"error: track {args.track_id}: {exc}", file=out)
            return EXIT_INVALID
        except BaselineNotFittedError as exc:
            print(f"error: {exc}", file=out)
            return EXIT_INVALID
        day_light = (
            None
            if args.start is None and args.date is None
            else daylight_at_start(ws, args.track_id, args.date)
        )
        if args.json:
            r = view.record
            ref = stored_track_ref(r.id, r.source_filename, r.planned_track_id)
            out.write(
                to_json(
                    scenario_report(
                        ref,
                        view.result,
                        view.observed,
                        view.dem,
                        view.personal,
                        args.start,
                        day_light,
                    )
                )
            )
            return EXIT_OK
        render.scenarios(view, out, args.start, day_light)
        return EXIT_OK

    return _with_workspace(args, out, action)


def _baseline(args: argparse.Namespace, out: TextIO) -> int:
    try:
        params = _params(args)
        baseline_params = BaselineParams(
            min_groups=args.min_routes,
            split_min_groups=args.min_routes_split,
            effort=args.effort,
        )
    except ValueError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_BAD_PARAMS

    def action(ws: Workspace) -> int:
        view = personal_baseline(ws, params, baseline_params)
        if args.json:
            out.write(to_json(baseline_report(view)))
        else:
            render.baseline(view, out)
        return EXIT_OK

    return _with_workspace(args, out, action)


def _progress(args: argparse.Namespace, out: TextIO) -> int:
    try:
        params = _params(args)
        baseline_params = BaselineParams(effort=args.effort)
        progress_params = ProgressParams(min_climb_gain_m=args.min_climb_gain_m)
    except ValueError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_BAD_PARAMS

    def action(ws: Workspace) -> int:
        view = progress(ws, params, baseline_params, progress_params)
        if args.json:
            out.write(to_json(progress_report(view)))
        else:
            render.progress(view, out)
        return EXIT_OK

    return _with_workspace(args, out, action)
