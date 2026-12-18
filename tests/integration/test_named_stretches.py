"""Named stretches stored (Phase 23.2, ADR-053): save, list, rename, delete,
the line of their own, and the upgrade to schema 10."""

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pytest

from alpha.application.named_stretches import (
    NamedStretchNotFoundError,
    delete_named_stretch,
    get_named_stretch,
    list_named_stretches,
    rename_named_stretch,
    save_named_stretch,
)
from alpha.application.stretch import StretchError
from alpha.application.tracks import (
    InvalidEditError,
    TrackNotFoundError,
    Workspace,
    delete_source_of_track,
    edit_track,
)
from alpha.domain.track import TrackKind
from alpha.persistence import Database
from alpha.persistence.schema import SCHEMA_VERSION
from tests.integration.test_baseline import add

# add(): 1 km due north climbing 50 m at a steady 1 m/s, a point every 10 m.


@pytest.fixture
def ws(tmp_path: Path) -> Iterator[Workspace]:
    workspace = Workspace(tmp_path)
    yield workspace
    workspace.close()


def test_a_stretch_of_an_activity_is_saved_with_its_line(ws: Workspace) -> None:
    walk = add(ws, "walk", 1.0)
    saved = save_named_stretch(ws, walk, 120.0, 480.0, "  The   climb ")
    assert saved.name == "The climb"
    assert saved.source_track_id == walk
    assert saved.source_kind is TrackKind.ACTIVITY
    # Widened to whole 50 m bins: 100..500 m, 20 m up.
    assert saved.start_distance_m == pytest.approx(100, rel=1e-3)
    assert saved.end_distance_m == pytest.approx(500, rel=1e-3)
    assert saved.distance_m == pytest.approx(400, rel=1e-3)
    assert saved.ascent_m == pytest.approx(20, abs=0.5)
    assert saved.descent_m == pytest.approx(0, abs=0.5)
    assert saved.elevation_series == "recorded"
    assert 41 <= saved.point_count <= 43
    with ws.db.transaction() as repo:
        line = repo.named_stretch_line(saved.id)
        track = repo.load_track(walk)
    assert line.point_count == saved.point_count
    first = int(np.flatnonzero(track.lat_deg == line.lat_deg[0])[0])
    n = line.point_count
    assert np.array_equal(line.lat_deg, track.lat_deg[first : first + n])
    assert np.array_equal(line.ele_raw_m, track.ele_raw_m[first : first + n])
    assert np.isnan(line.time_utc_s).all()  # no timestamps are kept
    assert line.name == "The climb"


def test_a_stretch_of_a_plan_is_saved(ws: Workspace) -> None:
    plan = add(ws, "plan", 1.0)
    edit_track(ws, plan, kind=TrackKind.PLANNED)
    saved = save_named_stretch(ws, plan, 0.0, 1000.0, "Whole plan")
    assert saved.source_kind is TrackKind.PLANNED


def test_a_track_of_unknown_kind_is_refused(ws: Workspace) -> None:
    track = add(ws, "walk", 1.0)
    edit_track(ws, track, kind=TrackKind.UNKNOWN)
    with pytest.raises(InvalidEditError, match="neither a plan nor an activity"):
        save_named_stretch(ws, track, 0.0, 500.0, "x")


def test_bad_ranges_and_short_stretches_are_refused(ws: Workspace) -> None:
    walk = add(ws, "walk", 1.0)
    with pytest.raises(StretchError):
        save_named_stretch(ws, walk, 480.0, 120.0, "reversed")
    with pytest.raises(StretchError, match="at least 200 m"):
        save_named_stretch(ws, walk, 120.0, 180.0, "short")  # 100..200 m
    with pytest.raises(TrackNotFoundError):
        save_named_stretch(ws, 99, 0.0, 500.0, "missing")
    assert list_named_stretches(ws) == []


def test_names_are_unique_without_regard_to_case(ws: Workspace) -> None:
    walk = add(ws, "walk", 1.0)
    first = save_named_stretch(ws, walk, 0.0, 500.0, "To the hut")
    with pytest.raises(InvalidEditError, match="exists already"):
        save_named_stretch(ws, walk, 500.0, 1000.0, "to THE hut")
    second = save_named_stretch(ws, walk, 500.0, 1000.0, "Above the hut")
    with pytest.raises(InvalidEditError, match="exists already"):
        rename_named_stretch(ws, second.id, "TO THE HUT")
    assert rename_named_stretch(ws, first.id, "To The Hut").name == "To The Hut"
    with pytest.raises(InvalidEditError, match="needs a name"):
        rename_named_stretch(ws, first.id, "   ")
    with pytest.raises(InvalidEditError, match="at most 200"):
        rename_named_stretch(ws, first.id, "x" * 201)
    assert [s.name for s in list_named_stretches(ws)] == ["To The Hut", "Above the hut"]


def test_delete_a_stretch_keeps_the_track(ws: Workspace) -> None:
    walk = add(ws, "walk", 1.0)
    saved = save_named_stretch(ws, walk, 0.0, 500.0, "x")
    delete_named_stretch(ws, saved.id)
    with pytest.raises(NamedStretchNotFoundError, match="no named stretch with id"):
        get_named_stretch(ws, saved.id)
    with pytest.raises(NamedStretchNotFoundError):
        delete_named_stretch(ws, saved.id)
    with ws.db.transaction() as repo:
        assert repo.get_track(walk) is not None
    connection = sqlite3.connect(ws.db.path)
    (points,) = connection.execute(
        "select count(*) from named_stretch_points"
    ).fetchone()
    connection.close()
    assert points == 0


def test_the_stretch_outlives_its_track(ws: Workspace) -> None:
    walk = add(ws, "walk", 1.0)
    saved = save_named_stretch(ws, walk, 120.0, 480.0, "The climb")
    delete_source_of_track(ws, walk, confirm=True)
    kept = get_named_stretch(ws, saved.id)
    assert kept.source_track_id is None
    assert (kept.name, kept.point_count, kept.distance_m) == (
        saved.name,
        saved.point_count,
        saved.distance_m,
    )
    with ws.db.transaction() as repo:
        assert repo.named_stretch_line(saved.id).point_count == saved.point_count


def test_version_9_database_gains_the_tables_after_a_backup(tmp_path: Path) -> None:
    path = tmp_path / "alpha.db"
    Database(path).close()
    connection = sqlite3.connect(path)
    connection.execute("drop table named_stretch_points")
    connection.execute("drop table named_stretches")
    connection.execute("update meta set value = '9'")
    connection.commit()
    connection.close()
    Database(path).close()
    connection = sqlite3.connect(path)
    version = connection.execute("select value from meta").fetchone()[0]
    tables = {r[0] for r in connection.execute("select name from sqlite_master")}
    connection.close()
    assert version == str(SCHEMA_VERSION) == "10"
    assert {"named_stretches", "named_stretch_points"} <= tables
    assert len(list((tmp_path / "backups").glob("alpha-*-before-schema-10.db"))) == 1
