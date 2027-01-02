"""The walk's clock along the way, for a replay (Phase 24.4, ADR-054): CLI,
JSON, API."""

import io
import json
from pathlib import Path

from fastapi.testclient import TestClient

from alpha.api import create_app
from alpha.cli import EXIT_NOT_FOUND, EXIT_OK, main
from alpha.report import REPORT_FORMAT_VERSION
from tests.helpers import LAT0
from tests.integration.test_methods_along import stored  # noqa: F401

# stored: 1 a walk of 1 km at a steady pace, one point every 10 s; 2 a plan.


def test_cli_text_and_json(stored: Path) -> None:  # noqa: F811
    out = io.StringIO()
    assert main(["--data-dir", str(stored), "replay", "1"], out=out) == EXIT_OK
    text = out.getvalue()
    assert "The walk's clock (recorded): elapsed" in text
    assert "Stops of 2 min or more:" in text and "none" in text

    out = io.StringIO()
    assert (
        main(["--data-dir", str(stored), "replay", "1", "--json"], out=out) == EXIT_OK
    )
    report = json.loads(out.getvalue())
    assert report["format_version"] == REPORT_FORMAT_VERSION
    assert report["provenance"] == "recorded" and report["unknown_reason"] is None
    r = report["replay"]
    s = r["samples"]
    assert len(s["elapsed_s"]) == len(s["moving_s"]) == len(s["distance_m"]) > 2
    assert s["elapsed_s"][0] == 0 and s["elapsed_s"][-1] == r["total_elapsed_s"]
    assert r["step_m"] == 25 and r["stop_min_s"] == 120 and r["stops"] == []
    assert [k["distance_m"] for k in r["kilometres"]] == [1000]
    assert f"{LAT0:.4f}" not in out.getvalue()  # no coordinates

    out = io.StringIO()
    assert main(["--data-dir", str(stored), "replay", "2"], out=out) == EXIT_OK
    assert "Replay unknown: a planned route has no recorded time" in out.getvalue()
    out = io.StringIO()
    assert main(["--data-dir", str(stored), "replay", "9"], out=out) == EXIT_NOT_FOUND


def test_api(stored: Path) -> None:  # noqa: F811
    with TestClient(create_app(stored), base_url="http://127.0.0.1") as client:
        r = client.get("/tracks/1/replay")
        assert r.status_code == 200, r.text
        assert r.json()["replay"]["total_moving_s"] > 0
        r = client.get("/tracks/2/replay")
        assert r.status_code == 200 and r.json()["replay"] is None
        assert client.get("/tracks/99/replay").status_code == 404
