"""The carried weight of an activity (Phase 18.3): storage, edit rules, the
schema 8 -> 9 upgrade, CLI, API, export, and Progress."""

import csv
import io
import json
import math
import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from alpha.api import create_app
from alpha.application.data_export import export_data
from alpha.application.tracks import (
    InvalidEditError,
    Workspace,
    delete_source_of_track,
    edit_track,
    edit_tracks,
    import_file,
)
from alpha.cli import EXIT_BAD_PARAMS, EXIT_INVALID, EXIT_OK, main
from alpha.domain.analysis import AnalysisParams
from alpha.domain.track import TrackKind
from alpha.persistence import Database
from alpha.persistence.schema import SCHEMA_VERSION
from alpha.report import data_export_csv, record_report
from tests.integration.test_baseline import add

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
ROUTE = (FIXTURES / "route_only.gpx").read_bytes()


@pytest.fixture
def ws(tmp_path: Path) -> Iterator[Workspace]:
    workspace = Workspace(tmp_path)
    yield workspace
    workspace.close()


def test_weight_is_stored_kept_cleared_and_reported(ws: Workspace) -> None:
    track_id = add(ws, "a", 1.0)
    assert edit_track(ws, track_id).carried_kg is None  # never defaulted
    assert edit_track(ws, track_id, carried_kg=8.5).carried_kg == 8.5
    kept = edit_track(ws, track_id, kind=TrackKind.ACTIVITY)  # other edits keep it
    assert record_report(kept)["carried_kg"] == 8.5
    assert edit_track(ws, track_id, carried_kg=0).carried_kg == 0  # nothing carried
    assert edit_track(ws, track_id, clear_carried_kg=True).carried_kg is None
    edit_track(ws, track_id, carried_kg=12)
    delete_source_of_track(ws, track_id, confirm=True)  # the note cascades
    with ws.db.transaction() as repo:
        assert repo.get_track(track_id) is None


@pytest.mark.parametrize("kg", [-0.5, 100.5, math.nan, math.inf])
def test_impossible_weights_are_refused_not_clipped(ws: Workspace, kg: float) -> None:
    track_id = add(ws, "a", 1.0)
    edit_track(ws, track_id, carried_kg=7)
    with pytest.raises(InvalidEditError, match="between 0 and 100 kg"):
        edit_track(ws, track_id, carried_kg=kg)
    with pytest.raises(InvalidEditError, match="between 0 and 100 kg"):
        edit_tracks(ws, [track_id], carried_kg=kg)
    with ws.db.transaction() as repo:
        record = repo.get_track(track_id)
        assert record is not None and record.carried_kg == 7  # unchanged


def test_only_activities_carry_and_not_set_and_clear(ws: Workspace) -> None:
    track_id = add(ws, "a", 1.0)
    with pytest.raises(InvalidEditError, match="at once"):
        edit_track(ws, track_id, carried_kg=5, clear_carried_kg=True)
    plan = import_file(ws, "plan.gpx", ROUTE).tracks[0].id
    edit_track(ws, plan, kind=TrackKind.PLANNED)
    with pytest.raises(InvalidEditError, match="carried weight applies to activities"):
        edit_track(ws, plan, carried_kg=5)
    with pytest.raises(InvalidEditError, match="nothing changed"):
        edit_tracks(ws, [track_id, plan], carried_kg=5)
    with ws.db.transaction() as repo:
        record = repo.get_track(track_id)
        assert record is not None and record.carried_kg is None  # none changed


def test_several_activities_at_once(ws: Workspace) -> None:
    ids = [add(ws, f"h{i}", 1.0 + i / 10) for i in range(3)]
    edited = edit_tracks(ws, ids, carried_kg=14)
    assert [r.carried_kg for r in edited] == [14, 14, 14]
    with ws.db.transaction() as repo:
        assert [r.carried_kg for r in repo.list_tracks()] == [14, 14, 14]


def test_version_8_database_gains_the_table_after_a_backup(tmp_path: Path) -> None:
    path = tmp_path / "alpha.db"
    Database(path).close()
    connection = sqlite3.connect(path)
    connection.execute("drop table track_loads")
    connection.execute("update meta set value = '8'")
    connection.commit()
    connection.close()
    Database(path).close()
    connection = sqlite3.connect(path)
    version = connection.execute("select value from meta").fetchone()[0]
    tables = {r[0] for r in connection.execute("select name from sqlite_master")}
    connection.close()
    assert version == str(SCHEMA_VERSION) and "track_loads" in tables
    backups = list(
        (tmp_path / "backups").glob(f"alpha-*-before-schema-{SCHEMA_VERSION}.db")
    )
    assert len(backups) == 1


def test_export_and_progress_carry_the_weight(ws: Workspace) -> None:
    light, heavy, unnoted = (add(ws, f"h{i}", 1.0 + i / 10) for i in range(3))
    edit_track(ws, light, carried_kg=6.5)
    edit_track(ws, heavy, carried_kg=15)
    rows = list(
        csv.DictReader(io.StringIO(data_export_csv(export_data(ws, AnalysisParams()))))
    )
    by_id = {int(r["track_id"]): r["carried_kg"] for r in rows}
    assert by_id == {light: "6.5", heavy: "15.0", unnoted: ""}  # empty: not noted


def test_cli_and_api(tmp_path: Path) -> None:
    ws = Workspace(tmp_path)
    track_id = add(ws, "a", 1.0)
    ws.close()
    base = ["--data-dir", str(tmp_path), "edit", str(track_id)]
    out = io.StringIO()
    assert main([*base, "--carried-kg", "8.5"], out=out) == EXIT_OK
    assert "[carried 8.5 kg]" in out.getvalue()
    for bad, code in (
        ("heavy", EXIT_BAD_PARAMS),
        ("-1", EXIT_INVALID),
        ("150", EXIT_INVALID),
    ):
        out = io.StringIO()
        assert main([*base, "--carried-kg", bad], out=out) == code
        assert "error" in out.getvalue()
    out = io.StringIO()
    assert main(["--data-dir", str(tmp_path), "progress", "--json"], out=out) == 0
    progress = json.loads(out.getvalue())
    assert [a["carried_kg"] for a in progress["activities"]] == [8.5]

    with TestClient(create_app(tmp_path), base_url="http://127.0.0.1") as client:
        assert client.get("/tracks").json()[0]["record"]["carried_kg"] == 8.5
        cleared = client.patch(f"/tracks/{track_id}", json={"clear_carried_kg": True})
        assert cleared.json()["carried_kg"] is None
        set_ = client.patch(f"/tracks/{track_id}", json={"carried_kg": 11})
        assert set_.json()["carried_kg"] == 11
        refused = client.patch(f"/tracks/{track_id}", json={"carried_kg": 101})
        assert refused.status_code == 409  # as every refused edit
        assert "between 0 and 100 kg" in refused.json()["error"]["message"]
        assert client.get("/progress").json()["activities"][0]["carried_kg"] == 11

    out = io.StringIO()
    assert main([*base, "--carried-kg", "none"], out=out) == EXIT_OK
    assert "carried" not in out.getvalue()
