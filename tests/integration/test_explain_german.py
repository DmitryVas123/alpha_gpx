"""The German explanation templates (Phase 18.2, ADR-043).

A template explanation is shown in German by building each sentence from its
template tree with the German dictionary (js/explain.js; mirrored in
tests/server_texts.py). Each German draft must pass every check a model's
German answer must pass (ADR-020): handed to ``explain`` as the answer of a
rewriter, it has to be accepted. Caveats are never sent to a model; they must
still have their German entries.
"""

import importlib.util
import json
import sys
from collections.abc import Callable, Iterator
from itertools import pairwise
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from alpha.api.reports import baseline_json, comparison_json, scenarios_json
from alpha.application.profiles import open_profile
from alpha.application.tracks import Workspace, show_track, track_records
from alpha.domain.analysis import AnalysisParams
from alpha.domain.scenarios import din_assumptions
from alpha.domain.text import text_tree
from alpha.explain import explain
from alpha.modelling import BaselineParams
from alpha.report import comparison_explanation_input, track_explanation_input
from tests.integration.test_page_i18n import german
from tests.server_texts import Matcher, render_tree

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "synthetic_hikes.py"
PARAMS = AnalysisParams(elevation="recorded")


@pytest.fixture(scope="module")
def reports(
    tmp_path_factory: pytest.TempPathFactory,
) -> Iterator[list[tuple[str, str, dict[str, Any]]]]:
    base = tmp_path_factory.mktemp("german")
    spec = importlib.util.spec_from_file_location("synthetic_hikes", SCRIPT)
    assert spec and spec.loader
    generator: ModuleType = importlib.util.module_from_spec(spec)
    sys.modules["synthetic_hikes"] = generator
    spec.loader.exec_module(generator)
    args = ["--invented", "--count", "6", "--interval-s", "10", "--data-dir"]
    assert generator.main([*args, str(base), "--import-into", "dev"]) == 0
    profile = open_profile(base, "dev")
    ws = Workspace(profile.data_dir, synthetic=True)
    try:
        with ws.db.transaction() as repo:
            ids = [r.id for r in repo.list_tracks()]
        found: list[tuple[str, str, dict[str, Any]]] = []
        baseline = BaselineParams()
        for track_id in ids:
            found.append(
                (
                    f"#{track_id} track",
                    "track",
                    track_explanation_input(show_track(ws, track_id, PARAMS)),
                )
            )
            for label, assumptions in (
                ("standard", din_assumptions(break_s=1800)),
                ("personal", None),
            ):
                report = scenarios_json(
                    ws,
                    track_id,
                    PARAMS,
                    assumptions=assumptions,
                    baseline=baseline,
                    multipliers=None,
                    break_s=1800,
                )
                found.append((f"#{track_id} {label}", "scenarios", report))
        found.append(("baseline", "baseline", baseline_json(ws, PARAMS, baseline)))
        for a, b in pairwise(ids):
            comparison = comparison_explanation_input(
                comparison_json(ws, a, b, PARAMS), None, track_records(ws, a, b)
            )
            found.append((f"#{b} vs #{a}", "comparison", comparison))
        yield found
    finally:
        ws.close()


def _templates(tree: object) -> set[str]:
    if not isinstance(tree, dict):
        return set()
    if "items" in tree:
        return set().union(*(_templates(t) for t in tree["items"]))
    return {tree["template"]}.union(*(_templates(v) for v in tree["params"].values()))


def _fixed(answer: str) -> Callable[[str, str], str]:
    return lambda system, user: answer


def test_every_german_template_passes_the_checks_of_a_model_answer(
    reports: list[tuple[str, str, dict[str, Any]]],
) -> None:
    de, rejected = german(), []
    matcher = Matcher(set(de))
    for label, topic, report in reports:
        template = explain(topic, report)
        main = [s for s in template.statements if not s.caveat]
        statements = [
            {
                "text": render_tree(text_tree(s.text), de, matcher),
                "facts": list(s.facts),
            }
            for s in main
        ]
        for s in main:  # every template of every sentence has its German
            assert _templates(text_tree(s.text)) <= de.keys(), (label, s.text)
        answer = json.dumps({"statements": statements}, ensure_ascii=False)
        result = explain(topic, report, _fixed(answer), language="German")
        if result.source != "model":
            rejected.append(f"{label}: {result.fallback_reasons}")
    assert rejected == []


def test_caveats_have_german_too(
    reports: list[tuple[str, str, dict[str, Any]]],
) -> None:
    de = german()
    matcher = Matcher(set(de))
    untranslated = set()
    for _label, topic, report in reports:
        for s in explain(topic, report).statements:
            if s.caveat and render_tree(text_tree(s.text), de, matcher) == s.text:
                untranslated.add(s.text)
    assert sorted(untranslated) == []
