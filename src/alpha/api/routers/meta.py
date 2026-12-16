"""The local page, the health check, local profiles (ADR-021), and the
offline basemap (ADR-022; downloaded from the page since Phase 21.5, ADR-050)."""

from datetime import date
from pathlib import Path
from typing import Any

from fastapi import APIRouter
from fastapi.responses import FileResponse, Response

from alpha import __version__
from alpha.api import schemas
from alpha.api.context import ContextDep
from alpha.api.errors import ERROR_RESPONSES, ApiError, invalid_params
from alpha.application.basemap import (
    ATTRIBUTION,
    BASEMAP_FILE,
    DEFAULT_MARGIN_M,
    DEFAULT_MAX_MB,
    DEFAULT_MAX_ZOOM,
    OfflinePlan,
    basemap_info,
    fetch_basemap,
    map_dir,
    offline_plan,
)
from alpha.application.paths import osm_data_available
from alpha.application.profiles import list_profiles
from alpha.application.relief import relief_info, relief_png
from alpha.basemap import latest_build
from alpha.basemap import ranges as build_ranges
from alpha.domain.text import msg
from alpha.report import (
    basemap_download_report,
    basemap_plan_report,
    profiles_report,
    relief_report,
)

STATIC = Path(__file__).resolve().parents[1] / "static"

router = APIRouter()


@router.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html", media_type="text/html")


@router.get("/health", tags=["meta"], response_model=schemas.Health)
def health(context: ContextDep) -> dict[str, Any]:
    return {
        "status": "ok",
        "version": __version__,
        "profile": context.profile.name,
        "synthetic_data": context.profile.synthetic,
        "osm_data": osm_data_available(context.base_dir),
    }


@router.get("/profiles", tags=["meta"], response_model=schemas.Profiles)
def profiles(context: ContextDep) -> dict[str, Any]:
    return profiles_report(list_profiles(context.base_dir), context.profile)


@router.put(
    "/profile",
    tags=["meta"],
    response_model=schemas.Profiles,
    responses=ERROR_RESPONSES,
    summary="Switch the active local profile (create profiles with the CLI)",
)
def select_profile(
    selection: schemas.ProfileSelection, context: ContextDep
) -> dict[str, Any]:
    context.switch_profile(selection.name)
    return profiles_report(list_profiles(context.base_dir), context.profile)


def _basemap(context: ContextDep) -> Path:
    # Shared by all profiles, like the terrain tiles: it holds no personal data.
    return map_dir(context.base_dir) / BASEMAP_FILE


@router.get("/map/info", tags=["meta"], response_model=schemas.MapInfo)
def map_info(context: ContextDep) -> dict[str, Any]:
    info = basemap_info(context.base_dir)
    build = None if info is None else info.get("build")
    return {
        "basemap": info is not None,
        "attribution": ATTRIBUTION,
        "build": build if isinstance(build, str) else None,
    }


DEFAULT_MARGIN_KM = DEFAULT_MARGIN_M / 1000
MAX_MB = 5000.0  # the most a page request may allow


def _basemap_plan(
    context: ContextDep, margin_km: float, max_zoom: int, max_mb: float
) -> OfflinePlan:
    if not 0 < max_mb <= MAX_MB:
        raise invalid_params(
            msg("max_mb must be above 0 and at most {high}", high=f"{MAX_MB:g}")
        )
    try:
        return offline_plan(context.base_dir, margin_km * 1000, max_zoom)
    except ValueError:
        raise invalid_params(
            msg("the margin must be 0 to 50 km and the most detailed zoom 0 to 15")
        ) from None


@router.get(
    "/map/basemap/plan",
    tags=["meta"],
    response_model=schemas.BasemapPlan,
    responses=ERROR_RESPONSES,
    summary="What downloading the offline basemap would cover (no network)",
)
def basemap_plan(
    context: ContextDep,
    margin_km: float = DEFAULT_MARGIN_KM,
    max_zoom: int = DEFAULT_MAX_ZOOM,
    max_mb: float = DEFAULT_MAX_MB,
) -> dict[str, Any]:
    offline = _basemap_plan(context, margin_km, max_zoom, max_mb)
    return basemap_plan_report(offline, max_mb, basemap_info(context.base_dir))


@router.post(
    "/map/basemap",
    tags=["meta"],
    response_model=schemas.BasemapDownload,
    responses=ERROR_RESPONSES,
    summary="Download the offline basemap around the tracks of every profile",
    description=(
        "What `alpha get-map --yes` does, for the page after the user "
        "confirmed it: reads the Protomaps build list and the build's index "
        "from build-metadata.protomaps.dev and build.protomaps.com, then the "
        "tiles of the areas around the tracks (snapped to whole zoom-12 "
        "tiles), unless they are larger than max_mb. The servers learn which "
        "tiles are read, never the tracks."
    ),
)
def download_basemap(
    context: ContextDep,
    margin_km: float = DEFAULT_MARGIN_KM,
    max_zoom: int = DEFAULT_MAX_ZOOM,
    max_mb: float = DEFAULT_MAX_MB,
) -> dict[str, Any]:
    offline = _basemap_plan(context, margin_km, max_zoom, max_mb)
    if not offline.boxes:
        raise ApiError(
            409, "NO_TRACKS", msg("no stored tracks: import some before getting a map")
        )
    if not context.basemap_lock.acquire(blocking=False):
        raise ApiError(
            409, "BASEMAP_BUSY", msg("the offline map is already being downloaded")
        )
    try:
        result = fetch_basemap(
            context.base_dir,
            offline,
            date.today(),
            latest_build,
            build_ranges,
            int(max_mb * 1e6),
        )
    finally:
        context.basemap_lock.release()
    return basemap_download_report(result, max_mb)


@router.get("/map/relief", tags=["meta"], response_model=schemas.ReliefInfo)
def map_relief(context: ContextDep) -> dict[str, Any]:
    """Which stored DEM datasets the map's relief is drawn from."""
    return relief_report(relief_info(context.profile.dem_dir))


@router.get("/map/relief/{z}/{x}/{y}.png", include_in_schema=False)
def map_relief_tile(z: int, x: int, y: int, context: ContextDep) -> Response:
    """A terrain-RGB tile built from stored DEM tiles; 204 where none is
    stored. Never downloads."""
    if not 0 <= z <= 22 or not (0 <= x < 2**z and 0 <= y < 2**z):
        raise ApiError(
            404,
            "TILE_NOT_FOUND",
            msg("no map tile {z}/{x}/{y}", z=f"{z}", x=f"{x}", y=f"{y}"),
        )
    with context.dem_lock:
        data = relief_png(context.profile.dem_dir, z, x, y)
    if data is None:
        return Response(status_code=204)
    return Response(data, media_type="image/png", headers={"Cache-Control": "no-cache"})


@router.get("/map/basemap.pmtiles", include_in_schema=False)
def basemap(context: ContextDep) -> FileResponse:
    """The offline basemap, read by the page with HTTP range requests."""
    path = _basemap(context)
    if not path.is_file():
        raise ApiError(
            404, "BASEMAP_MISSING", "no offline basemap; see 'alpha get-map'"
        )
    return FileResponse(path, media_type="application/octet-stream")
