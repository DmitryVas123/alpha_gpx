"""The local page, the health check, local profiles (ADR-021), and the
offline basemap (ADR-022)."""

from pathlib import Path
from typing import Any

from fastapi import APIRouter
from fastapi.responses import FileResponse, Response

from alpha import __version__
from alpha.api import schemas
from alpha.api.context import ContextDep
from alpha.api.errors import ERROR_RESPONSES, ApiError
from alpha.application.basemap import ATTRIBUTION, BASEMAP_FILE, basemap_info, map_dir
from alpha.application.paths import osm_data_available
from alpha.application.profiles import list_profiles
from alpha.application.relief import relief_info, relief_png
from alpha.domain.text import msg
from alpha.report import profiles_report, relief_report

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
