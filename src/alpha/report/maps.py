"""The offline basemap's plan and download (Phase 21.5, ADR-050): counts
and sizes only. The areas themselves are coordinates and never leave the
backend here."""

from typing import Any

from alpha.application.basemap import ATTRIBUTION, BasemapResult, OfflinePlan
from alpha.basemap import HOSTS as BASEMAP_HOSTS
from alpha.report.common import REPORT_FORMAT_VERSION


def basemap_plan_report(
    p: OfflinePlan, max_mb: float, info: dict[str, object] | None
) -> dict[str, Any]:
    """What a download would cover and whom it contacts; no network."""
    build = None if info is None else info.get("build")
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "basemap": info is not None,
        "build": build if isinstance(build, str) else None,
        "track_count": p.track_count,
        "area_count": len(p.boxes),
        "margin_km": round(p.margin_m / 1000, 3),
        "max_zoom": p.max_zoom,
        "tile_count_max": p.tile_count,
        "max_mb": max_mb,
        "hosts": list(BASEMAP_HOSTS),
        "attribution": ATTRIBUTION,
    }


def basemap_download_report(r: BasemapResult, max_mb: float) -> dict[str, Any]:
    """The build read and its size; downloaded is false above the limit."""
    e = r.extract
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "downloaded": r.path is not None,
        "build": r.build,
        "basemap_version": r.version,
        "tile_count": len(e.tiles),
        "size_mb": round(e.tile_bytes / 1e6, 1),
        "index_mb": round(e.directory_bytes / 1e6, 1),
        "request_count": e.requests,
        "max_mb": max_mb,
        "attribution": ATTRIBUTION,
    }
