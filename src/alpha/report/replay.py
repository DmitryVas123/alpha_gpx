"""The walk's clock along the way, for a replay (Phase 24.4, ADR-054)."""

from typing import Any

from alpha.application.replay import ReplayView
from alpha.domain.replay import REPLAY_STEP_M, STOP_MIN_S, Replay
from alpha.report.common import REPORT_FORMAT_VERSION, stored_track_ref

REPLAY_NOTES = (
    "The replay is the recorded walk: the time since the start and the "
    "moving time, with stops and recording gaps counted as not moving; "
    "stops of 2 min or more are listed.",
    "The dot is placed by the distance along the way on the simplified map "
    "line, not on the recorded GPS points.",
)


def _replay(r: Replay) -> dict[str, Any]:
    return {
        "step_m": REPLAY_STEP_M,
        "stop_min_s": STOP_MIN_S,
        "total_elapsed_s": round(r.total_elapsed_s, 0),
        "total_moving_s": round(r.moving_s[-1], 0),
        "samples": {
            "elapsed_s": [round(v, 0) for v in r.elapsed_s],
            "moving_s": [round(v, 0) for v in r.moving_s],
            "distance_m": [round(v, 1) for v in r.distance_m],
        },
        "kilometres": [
            {
                "distance_m": round(d, 1),
                "elapsed_s": round(e, 0),
                "moving_s": round(m, 0),
            }
            for d, e, m in r.kilometres
        ],
        "stops": [
            {
                "distance_m": round(s.distance_m, 1),
                "start_elapsed_s": round(s.start_elapsed_s, 0),
                "duration_s": round(s.duration_s, 0),
                "gap": s.gap,
            }
            for s in r.stops
        ],
    }


def replay_report(view: ReplayView) -> dict[str, Any]:
    """The recorded clock of an activity along the way. Times and distances
    along the profile only."""
    r = view.record
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "track": stored_track_ref(r.id, r.source_filename, r.planned_track_id),
        "provenance": "recorded",
        "analysis": {
            "algorithm_version": view.analysis.algorithm_version,
            "params_hash": view.analysis.params_hash,
        },
        "unknown_reason": view.unknown_reason,
        "replay": None if view.replay is None else _replay(view.replay),
        "notes": list(REPLAY_NOTES),
    }
