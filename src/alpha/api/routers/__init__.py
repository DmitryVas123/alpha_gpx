"""API routes, one router per topic (ARCHITECTURE.md §7)."""

from alpha.api.routers import (
    analysis,
    elevation,
    explanations,
    meta,
    stretches,
    tracks,
    trips,
    weather,
)

ROUTERS = (
    meta.router,
    tracks.router,
    analysis.router,
    elevation.router,
    explanations.router,
    weather.router,
    trips.router,
    stretches.router,
)

__all__ = ["ROUTERS"]
