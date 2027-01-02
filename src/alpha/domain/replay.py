"""The walk's clock along the way, for a replay (Phase 24.4, ADR-054).

Recorded values only: for an activity with timestamps, the time since the
start, the moving time (ADR-007's moving steps), and the distance along the
profile, sampled where the walk moved on by ``REPLAY_STEP_M`` or started or
stopped moving. During a stop the clock runs and the distance stays. No
coordinates: the page places the distance on the map line it already has.
"""

from dataclasses import dataclass

import numpy as np

from alpha.domain.analysis import Analysis
from alpha.domain.profile import cumulative_distance_m
from alpha.domain.timing import step_states
from alpha.domain.track import Track

REPLAY_STEP_M = 25.0  # a sample at least every 25 m of the way
STOP_MIN_S = 120.0  # not moving for 2 min or more is listed as a stop


@dataclass(frozen=True)
class Stop:
    """A run of not-moving steps of at least ``STOP_MIN_S``."""

    distance_m: float  # where it began, along the profile
    start_elapsed_s: float
    duration_s: float
    gap: bool  # True: a recording gap (no points), not a recorded stop


@dataclass(frozen=True)
class Replay:
    """Samples of the walk's clock; the three series have one value per
    sample, the distance never goes back."""

    elapsed_s: tuple[float, ...]
    moving_s: tuple[float, ...]
    distance_m: tuple[float, ...]
    kilometres: tuple[tuple[float, float, float], ...]  # (m, elapsed, moving)
    stops: tuple[Stop, ...]

    @property
    def total_elapsed_s(self) -> float:
        return self.elapsed_s[-1]


def replay(track: Track, analysis: Analysis) -> Replay | None:
    """The walk's clock along the profile; None without usable timestamps
    (a planned route, or time running backwards)."""
    p = analysis.params
    states = step_states(
        track, p.quality.gap_threshold_s, p.moving_window_s, p.moving_min_speed_m_s
    )
    if states is None:
        return None
    moving, gap = states
    dt = np.diff(track.time_utc_s)
    elapsed = np.concatenate(([0.0], np.cumsum(dt)))
    clock = np.concatenate(([0.0], np.cumsum(dt * moving)))
    # The profile's distance: never summed across source segments, and
    # never going back (a filtered step repeats the last accepted distance).
    distance = np.maximum.accumulate(
        cumulative_distance_m(track, p.distance_min_step_m)
    )

    keep = [0]
    for i in range(1, track.point_count):
        changed = i < len(moving) and moving[i] != moving[i - 1]
        if changed or distance[i] - distance[keep[-1]] >= REPLAY_STEP_M:
            keep.append(i)
    if keep[-1] != track.point_count - 1:
        keep.append(track.point_count - 1)
    idx = np.array(keep)

    return Replay(
        elapsed_s=tuple(float(v) for v in elapsed[idx]),
        moving_s=tuple(float(v) for v in clock[idx]),
        distance_m=tuple(float(v) for v in distance[idx]),
        kilometres=_kilometres(distance, elapsed, clock),
        stops=_stops(moving, gap, dt, distance, elapsed),
    )


def _kilometres(
    distance: np.ndarray, elapsed: np.ndarray, clock: np.ndarray
) -> tuple[tuple[float, float, float], ...]:
    """The clocks where the walk first reached each full kilometre, linear
    within the step that crossed it."""
    out = []
    for km in range(1, int(distance[-1] // 1000) + 1):
        target = km * 1000.0
        j = int(np.searchsorted(distance, target, side="left"))
        span = distance[j] - distance[j - 1]
        f = (target - distance[j - 1]) / span if span > 0 else 1.0
        out.append(
            (
                target,
                float(elapsed[j - 1] + f * (elapsed[j] - elapsed[j - 1])),
                float(clock[j - 1] + f * (clock[j] - clock[j - 1])),
            )
        )
    return tuple(out)


def _stops(
    moving: np.ndarray,
    gap: np.ndarray,
    dt: np.ndarray,
    distance: np.ndarray,
    elapsed: np.ndarray,
) -> tuple[Stop, ...]:
    """Runs of not-moving steps of at least ``STOP_MIN_S``; a run with a
    recording gap in it counts as a gap."""
    out = []
    i, n = 0, len(moving)
    while i < n:
        if moving[i]:
            i += 1
            continue
        j = i
        while j < n and not moving[j]:
            j += 1
        duration = float(dt[i:j].sum())
        if duration >= STOP_MIN_S:
            out.append(
                Stop(
                    distance_m=float(distance[i]),
                    start_elapsed_s=float(elapsed[i]),
                    duration_s=duration,
                    gap=bool(gap[i:j].any()),
                )
            )
        i = j
    return tuple(out)
