"""Plain text for the offline map and OpenStreetMap downloads."""

from typing import TextIO

from alpha.application.basemap import BasemapResult, OfflinePlan
from alpha.application.paths import (
    OfflineOsmPlan,
    OsmResult,
)


def map_plan(p: OfflinePlan, out: TextIO) -> None:
    print("Offline map (OpenStreetMap data, Protomaps basemap; ODbL)", file=out)
    print(
        f"  {p.track_count} track(s) in all profiles, {p.margin_m / 1000:g} km "
        f"around each: {len(p.boxes)} area(s) after joining overlaps",
        file=out,
    )
    print(f"  zoom 0-{p.max_zoom}: at most {p.tile_count} tiles", file=out)
    print(
        "  What the server learns: which map tiles are read, i.e. areas of "
        "about 10 x 7 km around your tracks. Never the tracks themselves.",
        file=out,
    )


def map_download(p: BasemapResult, max_mb: float, out: TextIO) -> None:
    e = p.extract
    print(
        f"Build {p.build} (basemap {p.version}): {len(e.tiles)} tiles, "
        f"{e.tile_bytes / 1e6:.1f} MB in {e.requests} request(s) "
        f"(index read: {e.directory_bytes / 1e6:.1f} MB; limit {max_mb:g} MB)",
        file=out,
    )


def osm_plan(p: OfflineOsmPlan, out: TextIO) -> None:
    print("OpenStreetMap path data (Geofabrik regional files; ODbL)", file=out)
    print(
        f"  {p.track_count} track(s) in all profiles: {len(p.boxes)} area(s) "
        "after joining overlaps",
        file=out,
    )
    print(
        "  With --yes: reads Geofabrik's region list, picks the smallest regions "
        "covering the areas, and downloads them whole. Geofabrik learns which "
        "regions, never the tracks.",
        file=out,
    )


def osm_download(r: OsmResult, max_mb: float, out: TextIO) -> None:
    for region, size in zip(r.regions, r.sizes, strict=True):
        print(f"  {region.id:<24} {size / 1e6:8.1f} MB  ({region.name})", file=out)
    print(f"  total {sum(r.sizes) / 1e6:.1f} MB (limit {max_mb:g} MB)", file=out)
