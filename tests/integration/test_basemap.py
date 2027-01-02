"""Offline basemap extract (ADR-023): tile math, range-request extract, the
Protomaps adapter, and `alpha get-map`. No network: a synthetic archive in
memory stands in for the Protomaps build."""

import gzip
import io
import json
import random
import urllib.error
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from pmtiles.reader import Reader
from pmtiles.tile import Compression, TileType, zxy_to_tileid
from pmtiles.writer import Writer

from alpha.application.tracks import Workspace, import_file
from alpha.basemap import Box, ExtractError, plan, write
from alpha.basemap import protomaps as pm
from alpha.basemap.tiles import expand, lonlat_to_tile, merge, snap, tile_edges
from alpha.cli import EXIT_OK, main
from tests.integration.test_baseline import hike

LON, LAT = 8.0, 46.0  # tests.helpers LAT0 / LON0: where hike() lies


# --- tile arithmetic -----------------------------------------------------------


def test_tile_numbers() -> None:
    assert lonlat_to_tile(0.0, 0.0, 0) == (0, 0)
    assert lonlat_to_tile(0.1, -0.1, 1) == (1, 1)
    assert lonlat_to_tile(-179.9, 85.0, 3) == (0, 0)
    edge = tile_edges(*lonlat_to_tile(LON, LAT, 12), 12)
    assert edge.west <= LON <= edge.east and edge.south <= LAT <= edge.north


def test_snap_and_merge() -> None:
    box = Box(LON, LAT, LON + 0.001, LAT + 0.001)
    grown = snap(expand(box, 3000), 12)
    assert grown.west < LON - 0.03 and grown.north > LAT + 0.02
    far = snap(Box(LON + 2, LAT, LON + 2.001, LAT + 0.001), 12)
    assert merge([grown, grown, far]) == [grown, far]
    with pytest.raises(ValueError):
        Box(1, 0, 0, 1)


# --- a synthetic source archive --------------------------------------------------


def _tile(z: int, x: int, y: int) -> bytes:
    return gzip.compress(f"{z}/{x}/{y}".encode(), mtime=0)


def _archive() -> bytes:
    """z0-9 around the hikes, plus a far-away block at z12 large enough
    that the writer needs leaf directories."""
    tiles: dict[int, bytes] = {}
    for z in range(0, 10):
        x0, y0 = lonlat_to_tile(LON - 1, LAT + 1, z)
        x1, y1 = lonlat_to_tile(LON + 1, LAT - 1, z)
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                tiles[zxy_to_tileid(z, x, y)] = _tile(z, x, y)
    # Far away at z12: gaps between tile ids, varied sizes, and repeated
    # contents keep the directory from compressing into the root, as in a
    # real build. These tiles are never extracted.
    rng = random.Random(1)
    pool = [bytes([j]) * rng.randint(1, 900) for j in range(200)]
    for x in range(0, 450, 3):
        for y in range(150):
            k = zxy_to_tileid(12, x, y)
            tiles[k] = (
                pool[rng.randrange(200)]
                if k % 2
                else rng.randbytes(rng.randint(1, 700))
            )
    buf = io.BytesIO()
    writer = Writer(buf)  # type: ignore[no-untyped-call]
    for tile_id in sorted(tiles):
        writer.write_tile(tile_id, tiles[tile_id])  # type: ignore[no-untyped-call]
    header = {
        "tile_type": TileType.MVT,
        "tile_compression": Compression.GZIP,
        "min_lon_e7": -1800000000,
        "min_lat_e7": -850000000,
        "max_lon_e7": 1800000000,
        "max_lat_e7": 850000000,
        "center_zoom": 0,
        "center_lon_e7": 0,
        "center_lat_e7": 0,
    }
    metadata = {"attribution": "synthetic", "vector_layers": []}
    writer.finalize(header, metadata)  # type: ignore[no-untyped-call]
    return buf.getvalue()


ARCHIVE = _archive()


def test_synthetic_archive_has_leaf_directories() -> None:
    from pmtiles.tile import deserialize_header

    assert deserialize_header(ARCHIVE[:127])["leaf_directory_length"] > 0


class Counting:
    """GetBytes over ARCHIVE, counting requests."""

    def __init__(self) -> None:
        self.calls: list[tuple[int, int]] = []

    def __call__(self, offset: int, length: int) -> bytes:
        self.calls.append((offset, length))
        return ARCHIVE[offset : offset + length]


def test_extract_contains_exactly_the_covering_tiles(tmp_path: Path) -> None:
    box = snap(expand(Box(LON, LAT, LON + 0.01, LAT + 0.01), 2000), 12)
    source = Counting()
    p = plan(source, [box], max_zoom=9)
    assert p.min_zoom == 0 and p.max_zoom == 9
    assert {t.tile_id for t in p.tiles} == {
        zxy_to_tileid(z, *xy)
        for z in range(10)
        for xy in {
            lonlat_to_tile(lon, lat, z)
            for lon in (box.west, box.east)
            for lat in (box.south, box.north)
        }
    }
    assert p.tile_bytes > 0 and p.requests >= 1
    planned_calls = len(source.calls)

    out = tmp_path / "map" / "basemap.pmtiles"
    assert write(source, p, out) == len(p.tiles)
    assert len(source.calls) - planned_calls == p.requests  # coalesced
    data = out.read_bytes()
    reader = Reader(lambda o, n: data[o : o + n])  # type: ignore[no-untyped-call]
    assert reader.metadata()["attribution"] == "synthetic"  # type: ignore[no-untyped-call]
    for z in range(10):
        x, y = lonlat_to_tile(LON, LAT, z)
        assert reader.get(z, x, y) == _tile(z, x, y)  # type: ignore[no-untyped-call]
    assert reader.get(12, 3, 3) is None  # type: ignore[no-untyped-call]
    assert not out.with_suffix(".pmtiles.part").exists()


def test_damaged_tile_leaves_the_old_file(tmp_path: Path) -> None:
    box = snap(Box(LON, LAT, LON, LAT), 12)
    p = plan(Counting(), [box], max_zoom=3)
    out = tmp_path / "basemap.pmtiles"
    out.write_bytes(b"old")

    def broken(offset: int, length: int) -> bytes:
        return b"\x00" * length

    with pytest.raises(ExtractError, match="damaged"):
        write(broken, p, out)
    assert out.read_bytes() == b"old"


def test_not_a_pmtiles_archive() -> None:
    with pytest.raises(ExtractError, match="PMTiles"):
        plan(lambda o, n: b"\x00" * n, [Box(0, 0, 1, 1)], 3)


# --- the Protomaps adapter (urlopen patched) ---------------------------------------


class FakeResponse(io.BytesIO):
    def __init__(self, data: bytes, status: int = 206) -> None:
        super().__init__(data)
        self.status = status

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()


def test_latest_build_is_at_least_a_day_old(monkeypatch: pytest.MonkeyPatch) -> None:
    builds = [
        {"key": "20261126.pmtiles", "version": "4.15.1"},
        {"key": "20261127.pmtiles", "version": "4.15.2"},
        {"key": "20261128.pmtiles", "version": "4.15.2"},  # today: may be uploading
        {"key": "../etc/passwd", "version": "x"},
    ]

    def urlopen(request: Any, timeout: float) -> FakeResponse:
        assert request.full_url == pm.BUILDS_URL
        assert request.get_header("User-agent") == "ALPHA-basemap/1.0"
        return FakeResponse(json.dumps(builds).encode(), 200)

    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    assert pm.latest_build(date(2026, 11, 28)) == ("20261127.pmtiles", "4.15.2")


def test_ranges_are_checked(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    def urlopen(request: Any, timeout: float) -> FakeResponse:
        seen.append(request.full_url)
        start, end = map(int, request.get_header("Range")[6:].split("-"))
        return FakeResponse(ARCHIVE[start : end + 1])

    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    get = pm.ranges("20261127.pmtiles")
    assert get(0, 7) == b"PMTiles"
    assert seen == ["https://build.protomaps.com/20261127.pmtiles"]

    monkeypatch.setattr(
        "urllib.request.urlopen", lambda r, timeout: FakeResponse(ARCHIVE, 200)
    )
    with pytest.raises(ExtractError, match="ignored the range"):
        get(0, 7)
    monkeypatch.setattr(
        "urllib.request.urlopen", lambda r, timeout: FakeResponse(b"PM")
    )
    with pytest.raises(ExtractError, match="expected 7 bytes"):
        get(0, 7)

    def refused(r: Any, timeout: float) -> FakeResponse:
        raise urllib.error.URLError("offline")

    monkeypatch.setattr("urllib.request.urlopen", refused)
    with pytest.raises(ExtractError, match="download failed"):
        get(0, 7)
    with pytest.raises(ExtractError, match="not a build name"):
        pm.ranges("https://evil.example/x.pmtiles")


# --- alpha get-map ----------------------------------------------------------------


def run(base: Path, *argv: str) -> tuple[int, str]:
    out = io.StringIO()
    return main(["--data-dir", str(base), *argv], out), out.getvalue()


@pytest.fixture
def stored(tmp_path: Path) -> Path:
    ws = Workspace(tmp_path)
    import_file(ws, "h.gpx", hike("h", 1.0))
    ws.close()
    return tmp_path


def _offline(monkeypatch: pytest.MonkeyPatch) -> None:
    def no_network(*args: object, **kwargs: object) -> object:
        raise AssertionError("no network without --yes")

    monkeypatch.setattr("urllib.request.urlopen", no_network)


def test_get_map_plans_without_network(
    stored: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _offline(monkeypatch)
    code, text = run(stored, "get-map")
    assert code == EXIT_OK
    assert "1 track(s)" in text and "Repeat with --yes" in text
    assert "Never the tracks" in text
    assert f"{LAT:.3f}" not in text  # no coordinates in the output
    assert not (stored / "map").exists()


def _fake_build(monkeypatch: pytest.MonkeyPatch) -> Callable[[], int]:
    source = Counting()
    monkeypatch.setattr(
        "alpha.cli.app.downloads.latest_build",
        lambda today: ("20261127.pmtiles", "4.15.2"),
    )
    monkeypatch.setattr("alpha.cli.app.downloads.build_ranges", lambda key: source)
    return lambda: len(source.calls)


def test_get_map_downloads_with_yes(
    stored: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_build(monkeypatch)
    code, text = run(stored, "get-map", "--yes", "--max-zoom", "9")
    assert code == EXIT_OK, text
    assert "Build 20261127.pmtiles" in text and "Wrote" in text
    assert (stored / "map" / "basemap.pmtiles").is_file()
    info = json.loads((stored / "map" / "basemap.json").read_text("utf-8"))
    assert info["build"] == "20261127.pmtiles" and info["zooms"] == [0, 9]
    assert "lat" not in json.dumps(info).lower()  # no coordinates recorded

    from fastapi.testclient import TestClient

    from alpha.api import create_app

    with TestClient(create_app(stored), base_url="http://127.0.0.1") as client:
        assert client.get("/map/info").json() == {
            "basemap": True,
            "attribution": "© OpenStreetMap contributors (ODbL), Protomaps",
            "build": "20261127.pmtiles",
        }


def test_get_map_refuses_above_the_limit(
    stored: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_build(monkeypatch)
    code, text = run(
        stored, "get-map", "--yes", "--max-zoom", "9", "--max-mb", "0.000001"
    )
    assert code != EXIT_OK and "larger than --max-mb" in text
    assert not (stored / "map" / "basemap.pmtiles").exists()


def test_get_map_without_tracks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _offline(monkeypatch)
    code, text = run(tmp_path, "get-map", "--yes")
    assert code == EXIT_OK and "No stored tracks" in text


# --- the page's download (Phase 21.5, ADR-050) --------------------------------------


def _fake_api_build(monkeypatch: pytest.MonkeyPatch) -> Callable[[], int]:
    source = Counting()
    monkeypatch.setattr(
        "alpha.api.routers.meta.latest_build",
        lambda today: ("20261127.pmtiles", "4.15.2"),
    )
    monkeypatch.setattr("alpha.api.routers.meta.build_ranges", lambda key: source)
    return lambda: len(source.calls)


def _no_coordinates(text: str) -> None:
    assert f"{LAT:.3f}" not in text and f"{LON:.3f}" not in text


def test_page_plans_the_basemap_without_network(
    stored: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from fastapi.testclient import TestClient

    from alpha.api import create_app

    _offline(monkeypatch)
    with TestClient(create_app(stored), base_url="http://127.0.0.1") as client:
        r = client.get("/map/basemap/plan")
        assert r.status_code == 200, r.text
        body = r.json()
        _no_coordinates(r.text)
        assert body["basemap"] is False and body["build"] is None
        assert body["track_count"] == 1 and body["area_count"] == 1
        assert (body["margin_km"], body["max_zoom"], body["max_mb"]) == (3.0, 15, 500.0)
        assert body["tile_count_max"] > 0
        assert body["hosts"] == ["build-metadata.protomaps.dev", "build.protomaps.com"]
        for bad in (
            {"max_mb": 0},
            {"max_mb": 6000},
            {"max_zoom": 16},
            {"margin_km": 60},
        ):
            r = client.get("/map/basemap/plan", params=bad)
            assert r.status_code == 422, bad
            assert r.json()["error"]["code"] == "INVALID_PARAMS"
    assert not (stored / "map").exists()


def test_page_downloads_the_basemap(
    stored: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    from fastapi.testclient import TestClient

    from alpha.api import create_app

    requests = _fake_api_build(monkeypatch)
    caplog.set_level("INFO")
    with TestClient(create_app(stored), base_url="http://127.0.0.1") as client:
        r = client.post("/map/basemap", params={"max_zoom": 9})
        assert r.status_code == 200, r.text
        body = r.json()
        _no_coordinates(r.text)
        assert body["downloaded"] is True and body["build"] == "20261127.pmtiles"
        assert body["tile_count"] > 0 and body["max_mb"] == 500.0
        assert requests() > 0
        assert client.get("/map/info").json()["basemap"] is True
        assert client.get("/map/basemap/plan").json()["build"] == "20261127.pmtiles"
    assert (stored / "map" / "basemap.pmtiles").is_file()
    _no_coordinates(caplog.text)


def test_page_download_refused_above_the_limit(
    stored: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from fastapi.testclient import TestClient

    from alpha.api import create_app

    _fake_api_build(monkeypatch)
    with TestClient(create_app(stored), base_url="http://127.0.0.1") as client:
        r = client.post("/map/basemap", params={"max_zoom": 9, "max_mb": 0.000001})
        assert r.status_code == 200, r.text
        assert r.json()["downloaded"] is False
    assert not (stored / "map" / "basemap.pmtiles").exists()


def test_page_download_errors(
    stored: Path,
    tmp_path_factory: pytest.TempPathFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """No tracks: 409 before any network; a failing server: 502 with a text
    the page can translate; one download at a time."""
    from fastapi.testclient import TestClient

    from alpha.api import create_app
    from alpha.domain.text import msg

    _offline(monkeypatch)
    empty = tmp_path_factory.mktemp("empty")
    with TestClient(create_app(empty), base_url="http://127.0.0.1") as client:
        r = client.post("/map/basemap")
        assert (r.status_code, r.json()["error"]["code"]) == (409, "NO_TRACKS")

    def unreachable(today: date) -> tuple[str, str]:
        raise ExtractError(
            msg("cannot read the Protomaps build list: {exc}", exc="down")
        )

    monkeypatch.setattr("alpha.api.routers.meta.latest_build", unreachable)
    with TestClient(create_app(stored), base_url="http://127.0.0.1") as client:
        r = client.post("/map/basemap")
        assert r.status_code == 502
        assert r.json()["error"] == {
            "code": "BASEMAP_DOWNLOAD_FAILED",
            "message": "cannot read the Protomaps build list: down",
        }
        context = client.app.state.context  # type: ignore[attr-defined]
        with context.basemap_lock:
            r = client.post("/map/basemap")
        assert (r.status_code, r.json()["error"]["code"]) == (409, "BASEMAP_BUSY")
