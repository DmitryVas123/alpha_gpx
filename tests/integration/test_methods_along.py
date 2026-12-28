"""The duration methods along one hike (Phase 24.3, ADR-054): CLI, JSON, API."""

import io
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from alpha.api import create_app
from alpha.application.tracks import Workspace, edit_track, import_file
from alpha.cli import EXIT_NOT_FOUND, EXIT_OK, main
from alpha.domain.track import TrackKind
from alpha.report import REPORT_FORMAT_VERSION
from tests.helpers import LAT0
from tests.integration.test_baseline import FIXTURES, add

# add(): 1 km due north climbing 50 m at a steady pace, one point every 10 s.


@pytest.fixture
def stored(tmp_path: Path) -> Path:
    ws = Workspace(tmp_path)
    add(ws, "walk", 1.0)
    plan = import_file(ws, "plan.gpx", (FIXTURES / "route_only.gpx").read_bytes())
    edit_track(ws, plan.tracks[0].id, kind=TrackKind.PLANNED)
    ws.close()
    return tmp_path


def test_cli_text_and_json(stored: Path) -> None:
    out = io.StringIO()
    assert main(["--data-dir", str(stored), "methods-along", "1"], out=out) == EXIT_OK
    text = out.getvalue()
    assert "Duration methods along the way (estimated" in text
    for label in ("DIN 33466 standard", "Naismith-Langmuir", "Tobler", "Swiss"):
        assert label in text
    assert "Recorded moving time" in text
    assert "How far apart, per kilometre" in text
    assert "not which one is right for you" in text

    out = io.StringIO()
    argv = ["--data-dir", str(stored), "methods-along", "1", "--json"]
    assert main(argv, out=out) == EXIT_OK
    report = json.loads(out.getvalue())
    assert report["format_version"] == REPORT_FORMAT_VERSION
    assert report["provenance"] == "estimated"
    a = report["along"]
    assert a["reference_method"] == "din33466"
    assert [m["method"] for m in a["methods"]] == [
        "din33466",
        "naismith_langmuir",
        "tobler",
        "swiss",
    ]
    n = len(a["distances_m"])
    assert a["distances_m"][0] == 0 and n == 22  # 0 and 21 bins (a short tail)
    din = a["methods"][0]
    assert din["provenance"] == "estimated" and len(din["moving_s"]) == n
    assert set(din["minus_reference_s"]) == {0}
    assert a["recorded"]["provenance"] == "recorded"
    assert len(a["recorded"]["moving_s"]) == n
    assert a["spread_classes"] == [1.5, 2.0] and len(a["kilometres"]) == 1
    assert len(report["notes"]) == 4
    assert f"{LAT0:.4f}" not in out.getvalue()  # no coordinates

    out = io.StringIO()
    assert main(["--data-dir", str(stored), "methods-along", "2"], out=out) == EXIT_OK
    assert "Recorded moving time" not in out.getvalue()  # a plan has none
    out = io.StringIO()
    argv = ["--data-dir", str(stored), "methods-along", "9"]
    assert main(argv, out=out) == EXIT_NOT_FOUND


def test_api(stored: Path) -> None:
    with TestClient(create_app(stored), base_url="http://127.0.0.1") as client:
        r = client.get("/tracks/1/methods-along")
        assert r.status_code == 200, r.text
        assert r.json()["along"]["recorded"] is not None
        r = client.get("/tracks/2/methods-along")
        assert r.status_code == 200, r.text
        assert r.json()["along"]["recorded"] is None
        assert len(r.json()["notes"]) == 3
        assert client.get("/tracks/99/methods-along").status_code == 404
