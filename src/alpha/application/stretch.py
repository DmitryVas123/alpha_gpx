"""A stretch of a stored track chosen on its profile (Phase 20.2, ADR-048),
from the stored track and its cached analysis. Nothing is stored; only
distances, elevations, and times leave this module, never coordinates
(ADR-022).
"""

from dataclasses import dataclass

from alpha.application.tracks import Workspace, show_track
from alpha.domain.analysis import Analysis, AnalysisParams
from alpha.domain.stretch import Stretch, stretch
from alpha.persistence import DemProfileRecord, TrackRecord


class StretchError(ValueError):
    """An empty, reversed, or out-of-range stretch, or a track without a
    profile."""


@dataclass(frozen=True)
class StretchView:
    record: TrackRecord
    analysis: Analysis
    stretch: Stretch
    dem: DemProfileRecord | None  # provenance when DEM elevation was used


def stretch_of(
    ws: Workspace,
    track_id: int,
    from_m: float,
    to_m: float,
    params: AnalysisParams | None = None,
) -> StretchView:
    view = show_track(ws, track_id, params)
    try:
        result = stretch(view.track, view.analysis, from_m, to_m)
    except ValueError as exc:
        raise StretchError(str(exc)) from exc
    return StretchView(view.record, view.analysis, result, view.dem)
