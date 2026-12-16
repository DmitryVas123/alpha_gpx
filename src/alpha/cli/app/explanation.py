"""Command for explanations."""

import argparse
from typing import Any, TextIO

from alpha.application.baseline import BaselineNotFittedError, personal_baseline
from alpha.application.elevation import (
    elevation_check,
)
from alpha.application.paths import (
    OsmDataMissingError,
    path_comparison,
    path_view,
)
from alpha.application.scenarios import (
    estimate_duration,
    estimate_personal,
)
from alpha.application.tracks import (
    Workspace,
    show_track,
    track_records,
)
from alpha.cli import render
from alpha.cli.app.common import (
    EXIT_BAD_PARAMS,
    EXIT_INVALID,
    EXIT_OK,
    EXIT_UNAVAILABLE,
    _params,
    _with_workspace,
)
from alpha.cli.app.tracks import _comparison_json
from alpha.domain.analysis import AnalysisParams
from alpha.domain.scenarios import (
    DEFAULT_SPEED_MULTIPLIERS,
    ScenarioInputError,
    din_assumptions,
)
from alpha.explain import explain
from alpha.llm import OllamaRewriter
from alpha.modelling import BaselineParams
from alpha.report import (
    baseline_report,
    comparison_explanation_input,
    elevation_check_report,
    explanation_report,
    path_comparison_report,
    path_report,
    scenario_report,
    stored_track_ref,
    to_json,
    track_explanation_input,
)


def _explain(args: argparse.Namespace, out: TextIO) -> int:
    needed = {
        "track": 1,
        "scenarios": 1,
        "elevation": 1,
        "paths": 1,
        "comparison": 2,
        "baseline": 0,
    }
    if len(args.track_ids) != needed[args.topic]:
        what = {0: "no track ID", 1: "one track ID", 2: "two track IDs (A B)"}
        print(
            f"error: 'explain {args.topic}' needs {what[needed[args.topic]]}",
            file=out,
        )
        return EXIT_BAD_PARAMS
    args.track_id = args.track_ids[0] if args.track_ids else None
    try:
        params = _params(args)
        baseline_params = BaselineParams(effort=args.effort)
    except ValueError as exc:
        print(f"error: {exc}", file=out)
        return EXIT_BAD_PARAMS

    def action(ws: Workspace) -> int:
        try:
            report = _report_for(args, ws, params, baseline_params)
        except (ScenarioInputError, BaselineNotFittedError) as exc:
            print(f"error: {exc}", file=out)
            return EXIT_INVALID
        except OsmDataMissingError as exc:
            print(f"error: {exc}", file=out)
            return EXIT_UNAVAILABLE
        rewriter = OllamaRewriter(args.model) if args.llm else None
        explanation = explain(
            args.topic, report, rewriter, model=args.model, language=args.language
        )
        notes = rewriter.notes if rewriter is not None else []
        if args.json:
            out.write(to_json(explanation_report(explanation, notes)))
        else:
            render.explanation(explanation, notes, out)
        return EXIT_OK

    return _with_workspace(args, out, action)


def _report_for(
    args: argparse.Namespace,
    ws: Workspace,
    params: AnalysisParams,
    baseline_params: BaselineParams,
) -> dict[str, Any]:
    """The same JSON report the matching command prints with --json."""
    if args.topic == "baseline":
        return baseline_report(personal_baseline(ws, params, baseline_params))
    if args.topic == "comparison":
        a, b = args.track_ids
        try:
            compared = path_comparison(ws, args.base_dir, a, b, params)
            ra, rb = compared.a.record, compared.b.record
            paths: dict[str, Any] | None = path_comparison_report(
                stored_track_ref(ra.id, ra.source_filename, ra.planned_track_id),
                stored_track_ref(rb.id, rb.source_filename, rb.planned_track_id),
                compared,
            )
        except OsmDataMissingError:
            paths = None  # explained without path type and surface
        return comparison_explanation_input(
            _comparison_json(ws, a, b, params), paths, track_records(ws, a, b)
        )
    if args.topic == "track":
        return track_explanation_input(show_track(ws, args.track_id, params))
    if args.topic == "paths":
        paths_view = path_view(ws, args.base_dir, args.track_id, params)
        pr = paths_view.record
        return path_report(
            stored_track_ref(pr.id, pr.source_filename, pr.planned_track_id),
            paths_view,
        )
    if args.topic == "elevation":
        view = elevation_check(ws, args.track_id, args.dataset, params)
        r = view.record
        return elevation_check_report(
            stored_track_ref(r.id, r.source_filename, r.planned_track_id), view
        )
    if args.personal:
        sv = estimate_personal(
            ws, args.track_id, params, baseline_params, break_s=args.break_min * 60
        )
    else:
        sv = estimate_duration(
            ws,
            args.track_id,
            din_assumptions(break_s=args.break_min * 60),
            DEFAULT_SPEED_MULTIPLIERS,
            params,
        )
    r = sv.record
    return scenario_report(
        stored_track_ref(r.id, r.source_filename, r.planned_track_id),
        sv.result,
        sv.observed,
        sv.dem,
        sv.personal,
    )
