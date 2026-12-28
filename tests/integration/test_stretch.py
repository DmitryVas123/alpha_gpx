"""A stretch of a stored track (Phase 20.2, ADR-048): CLI, JSON, API."""

import io
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from alpha.api import create_app
from alpha.application.stretch import StretchError, stretch_of
from alpha.application.tracks import Workspace, edit_track, import_file
from alpha.cli import EXIT_BAD_PARAMS, EXIT_OK, main
from alpha.domain.track import TrackKind
from alpha.report import REPORT_FORMAT_VERSION
from tests.helpers import LAT0
from tests.integration.test_baseline import FIXTURES, add

# add(): 1 km due north climbing 50 m at a steady 1 m/s, a point every 10 s.


@pytest.fixture
def stored(tmp_path: Path) -> Path:
    ws = Workspace(tmp_path)
    add(ws, "walk", 1.0)
    plan = import_file(ws, "plan.gpx", (FIXTURES / "route_only.gpx").read_bytes())
    edit_track(ws, plan.tracks[0].id, kind=TrackKind.PLANNED)
    ws.close()
    return tmp_path


def test_view_of_an_activity_and_a_plan(stored: Path) -> None:
    ws = Workspace(stored)
    walk = stretch_of(ws, 1, 120.0, 480.0)
    plan = stretch_of(ws, 2, 0.0, 50.0)
    with pytest.raises(StretchError):
        stretch_of(ws, 1, 480.0, 120.0)
    ws.close()
    s = walk.stretch
    # Widened to 100..500 m: 400 m, 20 m up (5 %), 400 s at 1 m/s.
    assert s.start_distance_m == pytest.approx(100, rel=1e-3)
    assert s.end_distance_m == pytest.approx(500, rel=1e-3)
    assert s.ascent_m == pytest.approx(20, abs=0.5)
    assert s.average_gradient_percent == pytest.approx(5, abs=0.1)
    assert s.moving_s == pytest.approx(400, rel=0.03)
    assert plan.stretch.moving_s is None


def test_cli_json_and_api(stored: Path) -> None:
    base = ["--data-dir", str(stored), "stretch", "1"]
    out = io.StringIO()
    assert main([*base, "--from-km", "0.12", "--to-km", "0.48"], out=out) == EXIT_OK
    text = out.getvalue()
    assert "Stretch 0.10-0.50 km" in text and "Ascent/descent  +20 m" in text
    assert "moving 0:0" in text

    out = io.StringIO()
    argv = [*base, "--from-km", "0.12", "--to-km", "0.48", "--json"]
    assert main(argv, out=out) == EXIT_OK
    report = json.loads(out.getvalue())
    assert report["format_version"] == REPORT_FORMAT_VERSION
    assert report["provenance"] == "calculated"
    assert report["requested"] == {"from_m": 120.0, "to_m": 480.0}
    assert report["first_bin"] == 2 and report["last_bin"] == 9
    assert report["elevation_series"]["source"] == "recorded"
    assert f"{LAT0:.4f}" not in out.getvalue()  # no coordinates

    out = io.StringIO()
    argv = [*base, "--from-km", "0.5", "--to-km", "0.2"]
    assert main(argv, out=out) == EXIT_BAD_PARAMS
    assert "a stretch needs 0 <= from < to" in out.getvalue()

    with TestClient(create_app(stored), base_url="http://127.0.0.1") as client:
        r = client.get("/tracks/1/stretch", params={"from_m": 0, "to_m": 1000})
        assert r.status_code == 200, r.text
        assert r.json()["ascent_m"] == pytest.approx(50, abs=0.5)
        r = client.get("/tracks/2/stretch", params={"from_m": 0, "to_m": 50})
        assert r.status_code == 200 and r.json()["moving_s"] is None
        r = client.get("/tracks/1/stretch", params={"from_m": 900, "to_m": 50_000})
        assert r.status_code == 422
        assert r.json()["error"]["code"] == "INVALID_PARAMS"
        r = client.get("/tracks/1/stretch", params={"from_m": 0})
        assert r.status_code == 422
        r = client.get("/tracks/99/stretch", params={"from_m": 0, "to_m": 50})
        assert r.status_code == 404
