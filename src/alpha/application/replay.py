"""The walk's clock along the way, for a replay (Phase 24.4, ADR-054), from
the stored track and its cached analysis. Only times and distances along the
profile leave this module, never coordinates (ADR-022).
"""

from dataclasses import dataclass

from alpha.application.tracks import Workspace, show_track
from alpha.domain.analysis import Analysis, AnalysisParams
from alpha.domain.replay import Replay, replay
from alpha.domain.text import msg
from alpha.domain.track import TrackKind
from alpha.persistence import TrackRecord


@dataclass(frozen=True)
class ReplayView:
    record: TrackRecord
    analysis: Analysis
    replay: Replay | None
    unknown_reason: str | None  # why replay is None


def replay_of(
    ws: Workspace, track_id: int, params: AnalysisParams | None = None
) -> ReplayView:
    view = show_track(ws, track_id, params)
    if view.record.kind is TrackKind.PLANNED:
        return ReplayView(
            view.record,
            view.analysis,
            None,
            msg("a planned route has no recorded time"),
        )
    result = replay(view.track, view.analysis)
    reason = (
        None
        if result is not None
        else msg("no usable timestamps (missing or running backwards)")
    )
    return ReplayView(view.record, view.analysis, result, reason)
