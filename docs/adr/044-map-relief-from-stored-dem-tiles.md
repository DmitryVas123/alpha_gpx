# ADR-044: Shaded relief on the map, from the elevation tiles already stored

-   Status: Accepted
-   Date: 2026-12-12
-   Phase: 18.4

## Context

The page's map (ADR-022) shows a vector basemap (ADR-023) and the track.
In the mountains, the shape of the land around a route is hard to read
from it. ALPHA already stores elevation tiles for the elevation check:
COP30 GeoTIFFs on a 0.25° grid from OpenTopography (ADR-012) and local
DGM1 tiles (ADR-013). A shaded relief can be drawn from them with no new
download and no new dependency: MapLibre (vendored) draws a `hillshade`
layer from "terrain-RGB" PNG tiles, and rasterio (already used in
`alpha.dem`) can write PNG.

## Decision

-   **Tiles:** `alpha.dem.relief` builds 256 px terrain-RGB tiles in the
    web map grid (`GET /map/relief/{z}/{x}/{y}.png`, encoding
    `height = -10000 m + (R·65536 + G·256 + B) · 0.1 m`) from the stored
    GeoTIFFs. It never downloads; where nothing is stored the answer is
    `204 No Content`, which MapLibre takes as an empty tile without an
    error. `GET /map/relief` says which dataset is drawn and its zoom range,
    with no coordinates.
-   **One dataset:** the coarsest with stored tiles: COP30 when any is
    stored, otherwise DGM1. Mixing them per pixel (DGM1 where it has data,
    COP30 elsewhere) was tried first. COP30 is a surface model (with trees),
    DGM1 a terrain model, so it showed straight seams at every edge of the
    1 km DGM1 tiles.
-   **One read grid for all tiles:** each tile reads the GeoTIFFs on a grid
    that is a power-of-two multiple of the DEM pixel, anchored at the CRS
    origin, with two DEM pixels beyond the tile; averaging when the DEM is
    finer than the map pixel, bilinear otherwise. With a grid of its own per
    tile, neighbouring tiles disagreed at their shared edge. Before these
    fixes, the height step across a tile edge was up to 7–11× the step
    between neighbouring pixels inside a tile (zoom 14); with the shared grid
    and the wider read, it is about 1.35× at zoom 12 and 1.4× at zoom 13 on
    COP30.
-   **Pixels without data in a tile that has some** get a smooth surface
    that meets the known heights (filled on a quarter-size grid, then
    smoothed), so the relief has no cliff at the edge of the stored area.
    Filling with the lowest height gave a cliff per tile; spreading values
    outward along rows and columns gave streaks. **These heights are for
    drawing only**: they enter no number ALPHA reports, and a tile with no
    data at all is not built.
-   **Zoom range:** from 9 (below that, a tile spans more than a COP30
    tile's width, and the relief would show mostly fill) up to 12 for COP30
    (about 26 m per pixel at 47°N, the DEM's own 30 m) and 15 for DGM1
    (about 3 m per pixel). Beyond that the map enlarges the last level.
-   **Cache:** each tile is built once into `<dem dir>/_relief/<stamp>/`,
    where the stamp is a hash of the drawn dataset and its GeoTIFFs' names,
    sizes, and times. A changed GeoTIFF gives a new stamp, and the old
    folder is removed. Tiles without data are remembered by an `.empty`
    file.
-   **On the page:** a "Relief" button on every map, off by default; the
    choice is kept in the browser. Without stored tiles the button is
    greyed out and its tooltip says how tiles get there. The layer lies
    below the basemap's labels. While it is shown, the map's attribution
    carries the dataset's full attribution, which its licence requires.

## Evidence

Measured on the personal reference data's stored tiles (4 COP30 tiles,
13 MiB; 29 DGM1 tiles, 101 MiB), building every relief tile over the
stored area. Times are from a laptop:

| Drawn | Relief tiles | Build, all | Per tile (median / max) | Cache | Cached read |
|---|---|---|---|---|---|
| COP30, zoom 9–12 | 114 | 6.2 s | 51 / 121 ms | 6.6 MiB | 17 ms |
| DGM1 only, zoom 9–15 | 108 | 13.0 s | 83 / 834 ms | 3.9 MiB | — |

-   **Exactness:** on a synthetic tilted plane (the test's COP30 tile), the
    decoded heights match the plane to within 0.1 m, and the encoding round
    trip to within 0.05 m (`tests/integration/test_relief.py`).
-   **Look:** checked in headless Edge around the reference activities. The
    COP30 relief shows no seams, also zoomed in beyond level 12.

## Consequences

-   **Nothing new is downloaded or sent.** Tiles are built on this computer
    from files that are already there. The relief appears around tracks
    whose elevation was checked with COP30, or where DGM1 tiles lie.
-   **Limitation, DGM1 only:** the 1 km DGM1 tiles usually cover a narrow
    strip along the tracks. The fill around the strip shows faint straight
    lines at some web-tile edges. With COP30 stored, COP30 is drawn instead.
-   **Limitation, finer detail:** DGM1's 1 m detail is not drawn when COP30
    is stored. Drawing it would need a smooth blend between the two models,
    which is left out.
-   **No tunable value enters an analysis:** the zoom range and fill
    settings are constants of `alpha.dem.relief`, not of `AnalysisParams`,
    because they change no reported number.

## Alternatives

-   **A hillshade raster rendered on the server** (a grey image per tile):
    fixed light direction and colour, and twice the work when the theme
    changes. Terrain-RGB lets MapLibre shade it.
-   **A downloaded relief or terrain tile service:** a network call and a
    new host for every map view; against local-first (ADR-022).
-   **One GeoTIFF mosaic per dataset, prebuilt:** larger on disk than the
    PNG cache, and rebuilt on every new tile.
