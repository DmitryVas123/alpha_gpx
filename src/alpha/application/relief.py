"""Shaded relief for the map (Phase 18.4, ADR-044): built from the DEM tiles
already stored, never downloaded. The tiles hold heights for drawing only."""

from dataclasses import dataclass
from pathlib import Path

from alpha.dem import (
    DATASETS,
    RELIEF_MINZOOM,
    relief_dataset,
    relief_sources,
    relief_tile,
)


@dataclass(frozen=True)
class ReliefInfo:
    dataset: str | None  # drawn from; None: no stored tiles, no relief
    stored: tuple[str, ...]  # every dataset with stored tiles
    attribution: str
    minzoom: int
    maxzoom: int


def relief_info(dem_dir: Path) -> ReliefInfo:
    """What the map can draw; no dataset: there is no relief yet."""
    sources = {s.dataset_id: s for s in relief_sources(dem_dir)}
    chosen = relief_dataset(dem_dir)
    return ReliefInfo(
        dataset=chosen,
        stored=tuple(sources),
        attribution="" if chosen is None else DATASETS[chosen].attribution,
        minzoom=RELIEF_MINZOOM,
        maxzoom=RELIEF_MINZOOM if chosen is None else sources[chosen].maxzoom,
    )


def relief_png(dem_dir: Path, z: int, x: int, y: int) -> bytes | None:
    """The terrain-RGB tile z/x/y, or None where nothing is stored."""
    return relief_tile(dem_dir, z, x, y)
