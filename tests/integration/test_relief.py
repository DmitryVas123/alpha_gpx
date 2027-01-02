"""Shaded relief for the map (Phase 18.4, ADR-044): terrain-RGB tiles built
from stored DEM GeoTIFFs, cached, never downloaded."""

import math
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from alpha.api import create_app
from alpha.application.relief import relief_info
from alpha.dem import relief
from alpha.dem.relief import (
    MINZOOM,
    RELIEF_DIRNAME,
    TILE_PX,
    decode_terrain_rgb,
    encode_terrain_rgb,
    pixel_centres,
    relief_tile,
)
from alpha.dem.tiles import tile_of
from tests.helpers import LAT0, LON0, geotiff_for_bounds, plane_elevation
from tests.integration.test_dem_local import write_tile

DEM_TILE = tile_of(LAT0 + 0.1, LON0 + 0.1)
DEM_TILE_SIZE = 0.25  # degrees (alpha.dem.tiles.TILE_DEG)


def store_cop30(dem_dir: Path) -> Path:
    """One stored COP30 tile (0.25 degree plus margin, 0.001 degree pixels)."""
    folder = dem_dir / "COP30"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{DEM_TILE.name}.tif"
    path.write_bytes(geotiff_for_bounds(DEM_TILE.request_bounds()))
    return path


def web_tile(lon: float, lat: float, z: int) -> tuple[int, int]:
    n = 2**z
    x = int((lon + 180.0) / 360.0 * n)
    y = int((1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n)
    return x, y


def inside(z: int) -> tuple[int, int]:
    """A web tile well inside the stored DEM tile."""
    return web_tile(DEM_TILE.west + 0.125, DEM_TILE.south + 0.125, z)


def test_terrain_rgb_round_trip_keeps_a_tenth_of_a_metre() -> None:
    heights = np.linspace(-430.0, 8848.86, TILE_PX * TILE_PX)
    back = decode_terrain_rgb(encode_terrain_rgb(heights))
    assert np.max(np.abs(back - heights)) <= 0.05 + 1e-9


def test_pixel_centres_follow_the_web_map_grid() -> None:
    lon, lat = pixel_centres(0, 0, 0)
    assert lon[0] == pytest.approx(-180.0 + 360.0 / 512)
    assert lon[TILE_PX - 1] == pytest.approx(180.0 - 360.0 / 512)
    assert lat[0] > 84.9 and lat[-1] < -84.9  # pixel centres of the 85.05 degree square
    assert lat[TILE_PX * 128] == pytest.approx(-lat[TILE_PX * 127], abs=1e-9)


def test_a_tile_inside_the_stored_area_carries_its_heights(tmp_path: Path) -> None:
    store_cop30(tmp_path)
    z = 12
    x, y = inside(z)
    data = relief_tile(tmp_path, z, x, y)
    assert data is not None and data[:8] == b"\x89PNG\r\n\x1a\n"
    lon, lat = pixel_centres(z, x, y)
    heights = decode_terrain_rgb(data)
    # The plane read on its own grid and sampled bilinearly: exact up to the
    # 0.1 m steps of the encoding.
    assert np.max(np.abs(heights - plane_elevation(lat, lon))) < 0.1


def test_known_heights_stay_and_the_rest_is_filled(tmp_path: Path) -> None:
    store_cop30(tmp_path)
    z = 10  # a web tile larger than the stored area around its corner
    x, y = web_tile(DEM_TILE.west, DEM_TILE.south + DEM_TILE_SIZE, z)
    data = relief_tile(tmp_path, z, x, y)
    assert data is not None
    heights = decode_terrain_rgb(data)
    lon, lat = pixel_centres(z, x, y)
    south, north, west, east = DEM_TILE.request_bounds()
    covered = (lat > south + 0.002) & (lat < north - 0.002)
    covered &= (lon > west + 0.002) & (lon < east - 0.002)
    assert covered.any() and (~covered).any()
    assert np.all(np.isfinite(heights))
    # Averaged on a coarser grid at this zoom: within a few metres on the plane.
    assert np.max(np.abs(heights[covered] - plane_elevation(lat, lon)[covered])) < 5


def test_nothing_where_nothing_is_stored(tmp_path: Path) -> None:
    assert relief_tile(tmp_path, 12, *inside(12)) is None  # no tiles at all
    assert relief_info(tmp_path).dataset is None
    store_cop30(tmp_path)
    far = web_tile(DEM_TILE.west + 40.0, DEM_TILE.south, 12)
    assert relief_tile(tmp_path, 12, *far) is None
    assert list((tmp_path / RELIEF_DIRNAME).rglob("*.empty"))  # remembered
    assert relief_tile(tmp_path, MINZOOM - 1, *inside(MINZOOM - 1)) is None
    with pytest.raises(ValueError):
        relief_tile(tmp_path, 3, 99, 0)


def test_tiles_are_kept_until_the_stored_tiles_change(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = store_cop30(tmp_path)
    z = 12
    x, y = inside(z)
    first = relief_tile(tmp_path, z, x, y)

    def no_build(*args: object) -> None:
        raise AssertionError("built again")

    monkeypatch.setattr(relief, "_heights", no_build)
    assert relief_tile(tmp_path, z, x, y) == first  # from the cache
    monkeypatch.undo()

    def higher(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
        return plane_elevation(lat, lon) + 100.0

    path.write_bytes(geotiff_for_bounds(DEM_TILE.request_bounds(), higher))
    second = relief_tile(tmp_path, z, x, y)
    assert second is not None and second != first
    stamps = [p for p in (tmp_path / RELIEF_DIRNAME).iterdir() if p.is_dir()]
    assert len(stamps) == 1  # the old stamp was removed


def test_the_coarsest_stored_dataset_is_drawn(tmp_path: Path) -> None:
    write_tile(tmp_path / "BY_DGM1", 400_000.0, 5_090_000.0)
    info = relief_info(tmp_path)
    assert (info.dataset, info.stored, info.maxzoom) == ("BY_DGM1", ("BY_DGM1",), 15)
    assert "Bayerische Vermessungsverwaltung" in info.attribution
    store_cop30(tmp_path)
    info = relief_info(tmp_path)
    assert info.dataset == "COP30" and set(info.stored) == {"COP30", "BY_DGM1"}
    assert (info.minzoom, info.maxzoom) == (MINZOOM, 12)
    assert "Copernicus" in info.attribution


def test_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def no_network(*args: object, **kwargs: object) -> None:
        raise AssertionError("the relief never downloads")

    monkeypatch.setattr("urllib.request.urlopen", no_network)
    with TestClient(create_app(tmp_path), base_url="http://127.0.0.1") as client:
        assert client.get("/map/relief").json()["dataset"] is None
        store_cop30(tmp_path / "dem")
        info = client.get("/map/relief").json()
        assert info["dataset"] == "COP30" and info["minzoom"] == MINZOOM
        x, y = inside(12)
        ok = client.get(f"/map/relief/12/{x}/{y}.png")
        assert ok.status_code == 200 and ok.headers["content-type"] == "image/png"
        far = web_tile(DEM_TILE.west + 40.0, DEM_TILE.south, 12)
        assert client.get(f"/map/relief/12/{far[0]}/{far[1]}.png").status_code == 204
        assert client.get("/map/relief/3/99/0.png").status_code == 404
