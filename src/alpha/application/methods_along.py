"""The duration methods along one hike (Phase 24.3, ADR-054), from the stored
track and its cached analysis. Nothing here is stored; only distances along
the profile and times leave this module, never coordinates (ADR-022).
"""

from dataclasses import dataclass

from alpha.application.tracks import Workspace, show_track
from alpha.domain.analysis import Analysis, AnalysisParams
from alpha.domain.methods_along import MethodsAlong, methods_along
from alpha.domain.text import msg
from alpha.domain.track import TrackKind
from alpha.persistence import DemProfileRecord, TrackRecord


@dataclass(frozen=True)
class MethodsAlongView:
    record: TrackRecord
    analysis: Analysis
    along: MethodsAlong | None
    unknown_reason: str | None  # why along is None
    dem: DemProfileRecord | None  # provenance when DEM elevation was used


def methods_along_of(
    ws: Workspace, track_id: int, params: AnalysisParams | None = None
) -> MethodsAlongView:
    """Every duration method along a plan or an activity; an activity's
    recorded moving time at the same points when it has timestamps."""
    view = show_track(ws, track_id, params)
    activity = view.record.kind is TrackKind.ACTIVITY
    along = methods_along(view.analysis, view.track if activity else None)
    reason = (
        None
        if along is not None
        else msg(
            "ascent and descent are unknown (incomplete elevation); every "
            "duration method needs both"
        )
    )
    return MethodsAlongView(view.record, view.analysis, along, reason, view.dem)
