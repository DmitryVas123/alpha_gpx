"""Terrain tiles for the map's relief (Phase 18.4, ADR-044).

The page's map draws shaded relief from "terrain-RGB" PNG tiles in the web
map grid (z/x/y, 256 px). ALPHA builds them from the DEM GeoTIFFs already
stored (downloaded COP30 tiles, local DGM1 tiles) and never downloads
anything for them. One dataset is drawn: the coarsest one with stored tiles
(COP30 before DGM1), because it covers whole 0.25° tiles evenly; mixing a
surface model (COP30, with trees) and a terrain model (DGM1) per pixel showed
seams at every edge of the finer one (ADR-044). A tile is built once and
kept in ``<dem dir>/_relief/<stamp>/``; the stamp changes when the stored
GeoTIFFs change, and older stamps are removed.

The heights are for drawing only: they enter no number ALPHA reports. Pixels
without DEM data in a tile that has some are filled by spreading the known
heights outward (so the relief shows no cliff at the edge of the stored
area); a tile with no data at all is not built.
"""

import hashlib
import math
import shutil
import warnings
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
import numpy.typing as npt
import rasterio
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.errors import NotGeoreferencedWarning
from rasterio.io import MemoryFile
from rasterio.merge import merge

from alpha.dem.datasets import DATASETS
from alpha.dem.local import LocalTile, _footprint
from alpha.dem.sampling import FloatArray, Grid, bilinear

TILE_PX = 256
RELIEF_DIRNAME = "_relief"
# Zoom levels a dataset's relief tiles are built for (ADR-044): from MINZOOM
# up to its MAXZOOM; the map enlarges the last level beyond that.
MINZOOM = 9
MAXZOOM = {"COP30": 12, "BY_DGM1": 15}
# Filling pixels without data (drawing only; ADR-044): on a grid of
# FILL_BLOCK x FILL_BLOCK blocks, with this many smoothing passes.
FILL_BLOCK = 4
SMOOTHING_STEPS = 200


@dataclass(frozen=True)
class ReliefSource:
    """A dataset with stored GeoTIFFs, for the map (no coordinates)."""

    dataset_id: str
    tiles: int
    maxzoom: int


def relief_dataset(dem_dir: Path) -> str | None:
    """The dataset the relief is drawn from: the coarsest with stored tiles."""
    sources = relief_sources(dem_dir)
    if not sources:
        return None
    return max(sources, key=lambda s: DATASETS[s.dataset_id].resolution_m).dataset_id


def relief_sources(dem_dir: Path) -> list[ReliefSource]:
    """The datasets that have stored GeoTIFFs; the relief's zoom range is
    MINZOOM to the largest of their MAXZOOM."""
    found = []
    for dataset_id in DATASETS:
        stored = _stored(dem_dir / dataset_id)
        if stored:
            found.append(
                ReliefSource(dataset_id, len(stored), MAXZOOM.get(dataset_id, 12))
            )
    return found


def relief_tile(dem_dir: Path, z: int, x: int, y: int) -> bytes | None:
    """The terrain-RGB PNG of tile z/x/y, or None where nothing is stored."""
    if not 0 <= z <= 22 or not (0 <= x < 2**z and 0 <= y < 2**z):
        raise ValueError(f"no tile {z}/{x}/{y}")
    chosen = relief_dataset(dem_dir)
    if chosen is None or z < MINZOOM:
        return None
    stored = _stored(dem_dir / chosen)
    stamp = _stamp(chosen, stored)
    folder = dem_dir / RELIEF_DIRNAME
    path = folder / stamp / str(z) / str(x) / f"{y}.png"
    empty = path.with_suffix(".empty")
    if path.is_file():
        return path.read_bytes()
    if empty.is_file():
        return None
    _drop_old_stamps(folder, stamp)
    heights = _heights(dem_dir / chosen, stored, z, x, y)
    if heights is not None:
        heights = _pad(heights.reshape(TILE_PX, TILE_PX)).ravel()
    path.parent.mkdir(parents=True, exist_ok=True)
    if heights is None:
        empty.touch()
        return None
    data = encode_terrain_rgb(heights)
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(data)
    temporary.replace(path)
    return data


# --- the web map grid ----------------------------------------------------------------


def pixel_centres(z: int, x: int, y: int) -> tuple[FloatArray, FloatArray]:
    """Longitude and latitude of the 256 x 256 pixel centres (row-major)."""
    steps = (np.arange(TILE_PX) + 0.5) / TILE_PX
    n = 2.0**z
    lon = (x + steps) / n * 360.0 - 180.0
    merc = np.pi * (1.0 - 2.0 * (y + steps) / n)
    lat = np.degrees(np.arctan(np.sinh(merc)))
    lon_grid, lat_grid = np.meshgrid(lon, lat)
    return lon_grid.ravel(), lat_grid.ravel()


# --- encoding ------------------------------------------------------------------------


def encode_terrain_rgb(heights_m: FloatArray) -> bytes:
    """A 256 x 256 PNG in the terrain-RGB encoding MapLibre reads ("mapbox"):
    height = -10000 m + (R * 65536 + G * 256 + B) * 0.1 m."""
    value = np.rint((heights_m.reshape(TILE_PX, TILE_PX) + 10000.0) * 10.0)
    value = np.clip(value, 0, 2**24 - 1).astype(np.uint32)  # far beyond any DEM
    bands = np.stack([(value >> 16) & 255, (value >> 8) & 255, value & 255]).astype(
        np.uint8
    )
    with warnings.catch_warnings(), MemoryFile() as memory:
        # A map tile has no georeference of its own: its z/x/y says where it is.
        warnings.simplefilter("ignore", NotGeoreferencedWarning)
        with memory.open(
            driver="PNG", width=TILE_PX, height=TILE_PX, count=3, dtype="uint8"
        ) as png:
            png.write(bands)
        return bytes(memory.read())


def decode_terrain_rgb(data: bytes) -> FloatArray:
    """Heights from a terrain-RGB PNG (for tests and measurements)."""
    with warnings.catch_warnings(), MemoryFile(data) as memory:
        warnings.simplefilter("ignore", NotGeoreferencedWarning)
        png = memory.open()
        r, g, b = (png.read(i).astype(np.float64) for i in (1, 2, 3))
        png.close()
    heights = -10000.0 + (r * 65536 + g * 256 + b) * 0.1
    return np.asarray(heights, dtype=np.float64).ravel()


# --- reading the stored GeoTIFFs -----------------------------------------------------


def _stored(directory: Path) -> tuple[LocalTile, ...]:
    if not directory.is_dir():
        return ()
    files = sorted(
        p
        for p in directory.rglob("*")
        if p.suffix.lower() in (".tif", ".tiff")
        and p.is_file()
        and RELIEF_DIRNAME not in p.parts
    )
    key = tuple(
        (p.relative_to(directory).as_posix(), p.stat().st_size, p.stat().st_mtime_ns)
        for p in files
    )
    return _footprints(str(directory), key)


@lru_cache(maxsize=8)
def _footprints(
    directory: str, files: tuple[tuple[str, int, int], ...]
) -> tuple[LocalTile, ...]:
    root = Path(directory)
    return tuple(_footprint(root / rel, rel, size, mtime) for rel, size, mtime in files)


def _stamp(dataset_id: str, stored: tuple[LocalTile, ...]) -> str:
    text = "\n".join([dataset_id, *(f"{t.path} {t.size} {t.mtime_ns}" for t in stored)])
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _drop_old_stamps(folder: Path, stamp: str) -> None:
    if not folder.is_dir():
        return
    for old in folder.iterdir():
        if old.is_dir() and old.name != stamp:
            shutil.rmtree(old, ignore_errors=True)


def _heights(
    directory: Path, stored: tuple[LocalTile, ...], z: int, x: int, y: int
) -> FloatArray | None:
    crs = {t.crs for t in stored}
    if len(crs) != 1:
        return None  # mixed systems: no relief rather than a wrong one
    (system,) = crs
    lon, lat = pixel_centres(z, x, y)
    transformer = Transformer.from_crs("EPSG:4326", system, always_xy=True)
    xs, ys = transformer.transform(lon, lat)
    px = np.asarray(xs, dtype=np.float64)
    py = np.asarray(ys, dtype=np.float64)
    # The tile's footprint in the dataset's CRS, one output pixel wider.
    step_x = float(np.max(np.abs(np.diff(px[:TILE_PX]))))
    step_y = float(np.max(np.abs(np.diff(py[::TILE_PX]))))
    bounds = (
        float(px.min()) - step_x,
        float(py.min()) - step_y,
        float(px.max()) + step_x,
        float(py.max()) + step_y,
    )
    native = min(min(t.res) for t in stored)
    # Read at about the output pixel size (averaging when the DEM is finer), on
    # a grid shared by all tiles: a power-of-two multiple of the DEM pixel,
    # anchored at the CRS origin. Each tile on its own grid gave steps at the
    # tile edges (ADR-044).
    ratio = min(step_x, step_y) / native
    res = native * 2 ** max(0, math.floor(math.log2(ratio))) if ratio > 1 else native
    # Two grid pixels beyond the outermost pixel centres: bilinear sampling
    # needs the grid pixel on each side.
    grid_bounds = (
        (math.floor(bounds[0] / res) - 2) * res,
        (math.floor(bounds[1] / res) - 2) * res,
        (math.ceil(bounds[2] / res) + 2) * res,
        (math.ceil(bounds[3] / res) + 2) * res,
    )
    sources = [
        directory / t.path
        for t in stored
        if t.bounds[0] < grid_bounds[2]
        and t.bounds[2] > grid_bounds[0]
        and t.bounds[1] < grid_bounds[3]
        and t.bounds[3] > grid_bounds[1]
    ]
    if not sources:
        return None
    resampling = Resampling.average if res > native else Resampling.bilinear
    with rasterio.Env():
        array, transform = merge(
            [str(s) for s in sources],
            bounds=grid_bounds,
            res=(res, res),
            nodata=math.nan,
            dtype="float64",
            resampling=resampling,
        )
    grid = Grid(
        values=np.asarray(array[0], dtype=np.float64),
        x0=transform.c,
        y0=transform.f,
        dx=transform.a,
        dy=transform.e,
    )
    heights = bilinear(grid, px, py)
    if not np.isfinite(heights).any():
        return None
    return heights


def _pad(values: FloatArray) -> FloatArray:
    """Fill pixels without data with a smooth surface that meets the known
    heights, so the relief shows no cliff at the edge of the stored area and
    no streaks. Solved on a quarter-size grid first, then smoothed at full
    size; the known heights never change. For drawing only."""
    unknown = ~np.isfinite(values)
    if not unknown.any():
        return values
    size = TILE_PX // FILL_BLOCK
    blocks = values.reshape(size, FILL_BLOCK, size, FILL_BLOCK)
    known = np.isfinite(blocks).sum(axis=(1, 3))
    small = np.where(
        known > 0, np.nansum(blocks, axis=(1, 3)) / np.maximum(known, 1), np.nan
    )
    small = _smooth(_spread(small), ~(known > 0), SMOOTHING_STEPS)
    out = values.copy()
    coarse = np.kron(small, np.ones((FILL_BLOCK, FILL_BLOCK)))
    out[unknown] = coarse[unknown]
    return _smooth(out, unknown, SMOOTHING_STEPS // 4)


def _spread(values: FloatArray) -> FloatArray:
    """Each missing pixel takes the mean of its known neighbours, ring by
    ring, until none is missing."""
    out = values.copy()
    for _ in range(2 * out.shape[0]):
        missing = ~np.isfinite(out)
        if not missing.any():
            break
        padded = np.pad(out, 1, constant_values=np.nan)
        near = np.stack(
            [padded[:-2, 1:-1], padded[2:, 1:-1], padded[1:-1, :-2], padded[1:-1, 2:]]
        )
        count = np.isfinite(near).sum(axis=0)
        fill = missing & (count > 0)
        out[fill] = np.nansum(near, axis=0)[fill] / count[fill]
    return out


def _smooth(values: FloatArray, free: npt.NDArray[np.bool_], steps: int) -> FloatArray:
    """Relax the ``free`` pixels towards the mean of their neighbours."""
    out = values.copy()
    for _ in range(steps):
        padded = np.pad(out, 1, mode="edge")
        mean = (
            padded[:-2, 1:-1] + padded[2:, 1:-1] + padded[1:-1, :-2] + padded[1:-1, 2:]
        ) / 4.0
        out[free] = mean[free]
    return out


__all__ = [
    "MAXZOOM",
    "MINZOOM",
    "ReliefSource",
    "decode_terrain_rgb",
    "encode_terrain_rgb",
    "pixel_centres",
    "relief_dataset",
    "relief_sources",
    "relief_tile",
]
