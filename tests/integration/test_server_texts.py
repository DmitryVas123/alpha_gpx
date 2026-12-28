"""ALPHA's own texts on the German page (Phase 18.1, ADR-043).

The server writes its notes, warnings, and error messages in English; the
page shows them in German when it knows them: a fixed text is a dictionary
key, a text with values was made by ``msg()`` from a template that is a key.
These tests check the templates in the source, that the page would recognise
each one as itself, and, on generated hikes, that every text the reports and
errors carry is one the page can translate.
"""

import importlib.util
import json
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from fastapi.testclient import TestClient

from alpha.api import create_app
from alpha.domain.text import msg
from tests.integration.test_page_i18n import german
from tests.server_texts import PLACEHOLDER, Matcher, templates

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "synthetic_hikes.py"
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"

# Report fields that hold a text for people (not codes, names, or labels of
# values the page translates itself).
TEXT_FIELDS = {
    "message",
    "note",
    "notes",
    "reason",
    "unknown_reason",
    "uncertainty_notes",
    "values_missing_reason",
    "terrain_slope_note",
    "points_note",
    "clock_note",
    "problem",
}
# Notes that are keys of context factors, not texts (``condition:wet``).
NOTE_KEY = ("condition:", "equipment:")
# The explanations' word-and-value template (alpha.explain.templates): it
# matches any two words, so the report texts are checked without it.
CATCH_ALL = "{word} {value}"


def test_msg_fills_the_template() -> None:
    assert msg("{n} of {m} points", n=3, m="7") == "3 of 7 points"
    assert msg("no values") == "no values"
    with pytest.raises(KeyError):
        msg("{n} points", m=1)


def test_templates_follow_the_rules() -> None:
    found = templates()
    assert len(found) > 80  # the scan found the server's templates
    problems = [f"{t.where}: {t.problem}" for t in found if t.problem]
    assert problems == []


def test_every_template_has_a_german_entry_with_its_placeholders() -> None:
    de = german()
    for t in templates():
        assert t.text in de, f"{t.where}: {t.text}"
        assert set(PLACEHOLDER.findall(de[t.text])) == t.params, t.where


def test_the_page_recognises_each_template_as_itself() -> None:
    """No template hides another: filled with sample values, each text
    matches its own template first (the order of js/notes.js)."""
    matcher = Matcher(set(german()))
    for t in templates():
        sample = t.text
        for i, name in enumerate(sorted(t.params)):
            sample = sample.replace("{" + name + "}", f"V{i}x")
        key = matcher.key_of(sample)
        assert key is not None, t.where
        # two templates may differ only in their placeholder names
        assert PLACEHOLDER.sub("{}", key) == PLACEHOLDER.sub("{}", t.text), t.where


# --- what the reports and errors carry ------------------------------------------------


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> Iterator[TestClient]:
    base = tmp_path_factory.mktemp("texts")
    spec = importlib.util.spec_from_file_location("synthetic_hikes", SCRIPT)
    assert spec and spec.loader
    generator: ModuleType = importlib.util.module_from_spec(spec)
    sys.modules["synthetic_hikes"] = generator
    spec.loader.exec_module(generator)
    args = ["--invented", "--count", "6", "--interval-s", "10", "--data-dir"]
    assert generator.main([*args, str(base), "--import-into", "dev"]) == 0
    with TestClient(
        create_app(base, profile="dev"), base_url="http://127.0.0.1"
    ) as test_client:
        route = (FIXTURES / "route_only.gpx").read_bytes()
        response = test_client.post(
            "/files", params={"filename": "r.gpx"}, content=route
        )
        assert response.status_code == 201
        plan = response.json()["tracks"][0]["id"]
        edit = test_client.patch(f"/tracks/{plan}", json={"kind": "planned"})
        assert edit.status_code == 200, edit.text
        yield test_client


def _texts(value: Any, key: str | None = None) -> Iterator[str]:
    if isinstance(value, dict):
        for k, v in value.items():
            yield from _texts(v, k)
    elif isinstance(value, list):
        for v in value:
            yield from _texts(v, key)
    elif (
        isinstance(value, str)
        and key in TEXT_FIELDS
        and value
        and not value.startswith(NOTE_KEY)  # context-factor keys, not texts
    ):
        yield value


def test_the_catch_all_would_hide_a_missing_text() -> None:
    assert Matcher({CATCH_ALL}).key_of("a note nobody translated") == CATCH_ALL
    assert Matcher(set()).key_of("a note nobody translated") is None


def test_every_text_of_the_reports_and_errors_can_be_translated(
    client: TestClient,
) -> None:
    ids = [t["record"]["id"] for t in client.get("/tracks").json()]
    plan = next(
        t["record"]["id"]
        for t in client.get("/tracks").json()
        if t["record"]["kind"]["value"] == "planned"
    )
    activities = [i for i in ids if i != plan]
    trip = client.post("/trips", json={"name": "Texts"}).json()["id"]
    client.post(f"/trips/{trip}/days", json={"planned_track_id": plan})
    client.post(f"/trips/{trip}/days", json={"activity_track_id": activities[0]})

    q = {"elevation": "recorded"}
    responses = []
    for track in ids:
        for part in (
            "",
            "/pacing",
            "/same-line",
            "/climbs",
            "/scenarios",
            "/methods-along",
            "/replay",
        ):
            responses.append(client.get(f"/tracks/{track}{part}", params=q))
        responses.append(
            client.get(
                f"/tracks/{track}/scenarios",
                params={**q, "assumptions": "personal", "start": "08:00"},
            )
        )
        responses.append(client.get(f"/tracks/{track}/plan-suggestions"))
        responses.append(client.get(f"/tracks/{track}/activity-suggestions"))
    for path in ("/data-check", "/baseline", "/progress", "/previews"):
        responses.append(client.get(path, params=q))
    for a, b in ((activities[0], activities[1]), (plan, activities[0])):
        responses.append(client.get("/comparisons", params={**q, "a": a, "b": b}))
    ids4 = ",".join(map(str, ids[:4]))
    responses.append(client.get("/alternatives", params={**q, "ids": ids4}))
    responses.append(client.get(f"/trips/{trip}", params=q))
    responses.append(
        client.get(f"/trips/{trip}", params={**q, "assumptions": "personal"})
    )
    # errors the page can meet
    responses += [
        client.get("/tracks/999"),
        client.get(f"/trips/{trip + 1}"),
        client.get(f"/tracks/{plan}", params={"elevation": "dem:COP30"}),
        client.get(f"/tracks/{plan}/paths", params=q),
        client.post(f"/tracks/{plan}/weather"),
        client.get(f"/tracks/{plan}/scenarios", params={**q, "start": "25:00"}),
        client.get(f"/tracks/{plan}", params={"elevation": "dem:NOPE"}),
        client.post("/files", params={"filename": "x.gpx"}, content=b"not xml"),
        client.patch(f"/tracks/{plan}", json={"effort": "hard"}),
        client.post(f"/trips/{trip}/days/1/move", json={"to": 9}),
    ]

    texts = {t for r in responses for t in _texts(r.json())}
    assert len(texts) > 40  # the run reached the reports
    # Without the explanations' catch-all "{word} {value}", which would
    # match any text with a space and so hide a missing entry.
    matcher = Matcher(set(german()) - {CATCH_ALL})
    untranslated = sorted(t for t in texts if matcher.key_of(t) is None)
    assert untranslated == [], json.dumps(untranslated, indent=1, ensure_ascii=False)
