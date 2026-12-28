"""Named stretches (Phases 23.2 and 23.3, ADR-053): save, list, rename,
delete, the line of their own, the upgrade to schema 10, every walk over a
stretch, and the commands."""

import io
import json
import sqlite3
from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from alpha.api import create_app
from alpha.application.named_stretches import (
    NamedStretchNotFoundError,
    delete_named_stretch,
    get_named_stretch,
    list_named_stretches,
    rename_named_stretch,
    save_named_stretch,
    walks_over,
)
from alpha.application.stretch import StretchError
from alpha.application.tracks import (
    InvalidEditError,
    TrackNotFoundError,
    Workspace,
    delete_source_of_track,
    edit_track,
    import_file,
)
from alpha.cli import EXIT_BAD_PARAMS, EXIT_INVALID, EXIT_NOT_FOUND, EXIT_OK, main
from alpha.domain.track import TrackKind
from alpha.persistence import Database
from alpha.persistence.schema import SCHEMA_VERSION
from alpha.report import REPORT_FORMAT_VERSION
from tests.helpers import DEG_PER_METRE, LAT0, gpx_doc, trk, trkpt
from tests.integration.test_baseline import START, add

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
    # The number of a deleted stretch is not given again.
    again = save_named_stretch(ws, walk, 0.0, 500.0, "x")
    assert again.id == saved.id + 1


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


# --- every walk over a stretch (23.3) --------------------------------------------
#
# Three walks of the same 1 km line at 1.0, 1.2, and 0.8 m/s. The stretch
# 100..500 m climbs 20 m: DIN 33466 needs 400 m at 4 km/h = 360 s and 20 m
# at 300 m/h = 240 s, so 360 + 240 / 2 = 480 s. Speed factors 480/400 = 1.2,
# 480/333 = 1.44, 480/500 = 0.96; the median is 1.2, so the ratios are 1.0,
# 1.2, and 0.8: the last two are beyond 0.92..1.08.


def test_every_walk_over_the_stretch_by_date(ws: Workspace) -> None:
    walks = [add(ws, f"w{i}", speed) for i, speed in enumerate((1.0, 1.2, 0.8))]
    saved = save_named_stretch(ws, walks[0], 120.0, 480.0, "The climb")
    view = walks_over(ws, saved.id)
    assert view.activities_compared == 3 and view.left_out == ()
    assert [w.record.id for w in view.walks] == walks  # same start: by ID
    for w in view.walks:
        assert w.measured.start_distance_m == pytest.approx(100, rel=1e-3)
        assert w.measured.end_distance_m == pytest.approx(500, rel=1e-3)
        assert w.din_moving_s == pytest.approx(480, rel=0.02)
    factors = [w.speed_factor for w in view.walks]
    assert factors == pytest.approx([1.2, 1.44, 0.96], rel=0.03)
    ratios = [w.ratio_to_median for w in view.walks]
    assert ratios == pytest.approx([1.0, 1.2, 0.8], rel=0.03)
    assert [w.beyond_chance for w in view.walks] == [False, True, True]
    # Time against distance (24.2): every 50 m of the stretch's 400 m, from
    # 0 to the walk's moving time over it (400 m at 1.0, 1.2, 0.8 m/s).
    for w, seconds in zip(view.walks, (400, 333, 500), strict=True):
        assert w.moving_along is not None and len(w.moving_along) == 9
        assert w.moving_along[0] == 0
        assert w.moving_along[-1] == pytest.approx(seconds, rel=0.03)
        assert w.moving_along[4] == pytest.approx(seconds / 2, rel=0.05)


def test_two_walks_give_no_ratio(ws: Workspace) -> None:
    walks = [add(ws, f"w{i}", speed) for i, speed in enumerate((1.0, 1.2))]
    saved = save_named_stretch(ws, walks[0], 120.0, 480.0, "x")
    view = walks_over(ws, saved.id)
    assert len(view.walks) == 2
    assert all(w.speed_factor is not None for w in view.walks)
    assert all(w.ratio_to_median is None for w in view.walks)
    assert all(w.beyond_chance is None for w in view.walks)


def test_a_walk_the_other_way_is_named_as_left_out(ws: Workspace) -> None:
    up = add(ws, "up", 1.0)
    saved = save_named_stretch(ws, up, 120.0, 480.0, "The climb")
    points = [
        trkpt(
            LAT0 + (1000 - 10 * i) * DEG_PER_METRE,
            ele=550 - 5 * i / 10,
            time=(START + timedelta(seconds=10 * i)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        )
        for i in range(101)
    ]
    data = gpx_doc(trk(points, name="down", type_="hiking"))
    down = import_file(ws, "down.gpx", data).tracks[0].id
    edit_track(ws, down, kind=TrackKind.ACTIVITY)
    view = walks_over(ws, saved.id)
    assert [w.record.id for w in view.walks] == [up]
    assert [(x.track_id, x.reason) for x in view.left_out] == [
        (down, "walked the other way")
    ]


def test_a_plan_is_not_a_walk(ws: Workspace) -> None:
    plan = add(ws, "plan", 1.0)
    edit_track(ws, plan, kind=TrackKind.PLANNED)
    saved = save_named_stretch(ws, plan, 120.0, 480.0, "x")
    walk = add(ws, "walk", 1.0)
    view = walks_over(ws, saved.id)
    assert [w.record.id for w in view.walks] == [walk]
    assert view.activities_compared == 1


def run(data: Path, *argv: str) -> tuple[int, str]:
    out = io.StringIO()
    code = main(["--data-dir", str(data), *argv], out=out)
    return code, out.getvalue()


def test_the_commands(tmp_path: Path) -> None:
    ws = Workspace(tmp_path)
    for i, speed in enumerate((1.0, 1.2, 0.8)):
        add(ws, f"w{i}", speed)
    ws.close()

    code, text = run(tmp_path, "stretches", "list")
    assert code == EXIT_OK and "No named stretches" in text
    stretch = ("stretch", "1", "--from-km", "0.12", "--to-km", "0.48")
    code, text = run(tmp_path, *stretch, "--save", "The climb")
    assert code == EXIT_OK
    assert 'Saved as #1 "The climb"  0.40 km  +20 m / 0 m  from activity #1' in text
    code, text = run(tmp_path, *stretch, "--save", "the CLIMB")
    assert code == EXIT_INVALID and "exists already" in text
    code, text = run(
        tmp_path,
        "stretch",
        "1",
        "--from-km",
        "0.12",
        "--to-km",
        "0.18",
        "--save",
        "short",
    )
    assert code == EXIT_BAD_PARAMS and "at least 200 m" in text
    code, text = run(tmp_path, *stretch, "--save", "Again", "--json")
    report = json.loads(text)
    assert report["saved_as"]["id"] == 2 and report["saved_as"]["name"] == "Again"

    code, text = run(tmp_path, "stretches", "show", "1")
    assert code == EXIT_OK
    assert "Walked 3 times" in text
    # Plain words against the median (24.5), and each walk's ascent over
    # its 400 m of the 50 m climb.
    assert text.count("as usual here") == 1
    assert text.count("faster than usual here") == 1
    assert text.count("slower than usual here") == 1
    assert text.count("+20 m") == 4  # the stretch and its three walks
    code, text = run(tmp_path, "stretches", "show", "1", "--json")
    report = json.loads(text)
    assert report["format_version"] == REPORT_FORMAT_VERSION == "56"
    assert report["stretch"]["name"] == "The climb"
    assert [w["track_id"] for w in report["walks"]] == [1, 2, 3]
    assert [w["beyond_chance"] for w in report["walks"]] == [False, True, True]
    # No coordinates: no such keys, and not the fixture's latitude.
    assert '"lat' not in text and '"lon' not in text
    assert f"{LAT0:.3f}"[:-1] not in text

    code, text = run(tmp_path, "stretches", "list", "--json")
    assert [s["name"] for s in json.loads(text)["stretches"]] == ["The climb", "Again"]
    code, text = run(tmp_path, "stretches", "rename", "2", "Once more")
    assert code == EXIT_OK and '#2 "Once more"' in text
    code, text = run(tmp_path, "stretches", "delete", "2")
    assert code == EXIT_OK and "Add --yes" in text
    code, text = run(tmp_path, "stretches", "delete", "2", "--yes")
    assert code == EXIT_OK and "Deleted named stretch #2" in text
    code, text = run(tmp_path, "stretches", "show", "2")
    assert code == EXIT_NOT_FOUND and "no named stretch with id 2" in text


def test_the_routes(tmp_path: Path) -> None:
    ws = Workspace(tmp_path)
    for i, speed in enumerate((1.0, 1.2, 0.8)):
        add(ws, f"w{i}", speed)
    ws.close()
    with TestClient(create_app(tmp_path), base_url="http://127.0.0.1") as c:
        assert c.get("/stretches").json()["stretches"] == []
        body = {"track_id": 1, "from_m": 120, "to_m": 480, "name": "The climb"}
        r = c.post("/stretches", json=body)
        assert r.status_code == 201, r.text
        assert r.json()["id"] == 1 and r.json()["distance_m"] == pytest.approx(
            400, 0.01
        )
        r = c.post("/stretches", json={**body, "name": "the climb"})
        assert (r.status_code, r.json()["error"]["code"]) == (409, "INVALID_EDIT")
        r = c.post("/stretches", json={**body, "to_m": 180, "name": "short"})
        assert (r.status_code, r.json()["error"]["code"]) == (422, "INVALID_PARAMS")
        r = c.post("/stretches", json={**body, "name": ""})
        assert r.status_code == 422
        r = c.post("/stretches", json={**body, "track_id": 99, "name": "x"})
        assert (r.status_code, r.json()["error"]["code"]) == (404, "TRACK_NOT_FOUND")

        r = c.get("/stretches/1")
        assert r.status_code == 200, r.text
        walks = r.json()["walks"]
        assert [w["beyond_chance"] for w in walks] == [False, True, True]
        assert r.json()["chance_range"] == [0.92, 1.08]

        r = c.patch("/stretches/1", json={"name": "Up the hill"})
        assert r.status_code == 200 and r.json()["name"] == "Up the hill"
        assert c.delete("/stretches/1").json() == {"stretch_id": 1, "deleted": True}
        r = c.get("/stretches/1")
        assert (r.status_code, r.json()["error"]["code"]) == (404, "STRETCH_NOT_FOUND")
        assert c.get("/tracks/1").status_code == 200  # the track stays
