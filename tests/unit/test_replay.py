"""The walk's clock along the way, for a replay (Phase 24.4, ADR-054).

The hike of ``test_pacing``: 9 km, 3.3 s per 2 m up the first third, 1.8 s
on the flat, 2.52 s down (4950 s, 2700 s, 3780 s), here with a stop of
600 s at 1500 m, a point every 5 s while standing. By hand: km 1 is
reached after 1000 / 2 x 3.3 = 1650 s; km 2 after 3300 s of moving and
3900 s since the start; the walk ends after 11430 s of moving and 12030 s
since the start.
"""

import numpy as np
import pytest

from alpha.domain.analysis import AnalysisParams, analyse
from alpha.domain.replay import REPLAY_STEP_M, STOP_MIN_S, Replay, replay
from alpha.domain.track import Track
from tests.helpers import DEG_PER_METRE, LAT0, make_track
from tests.unit.test_pacing import hike

# The moving detector's 20 s window blurs a stop's edges by a few seconds.
EDGE_S = 30.0


def with_stop(at_m: float = 1500, stop_s: float = 600) -> Track:
    """The hike, standing still at ``at_m`` for ``stop_s`` with a point every
    5 s (a recorded stop, not a recording gap)."""
    h = hike()
    k = int(at_m / 2)  # points every 2 m
    standing = np.arange(5.0, stop_s + 1e-9, 5.0)
    n = len(standing)
    time = np.concatenate(
        (
            h.time_utc_s[: k + 1],
            h.time_utc_s[k] + standing,
            h.time_utc_s[k + 1 :] + stop_s,
        )
    )
    return make_track(
        np.insert(h.lat_deg, k + 1, np.full(n, h.lat_deg[k])),
        None,
        np.insert(h.ele_raw_m, k + 1, np.full(n, h.ele_raw_m[k])),
        time,
    )


def clock(track: Track) -> Replay:
    r = replay(track, analyse(track, AnalysisParams()))
    assert r is not None
    return r


def test_the_clock_along_a_walk_with_a_stop() -> None:
    r = clock(with_stop())
    assert r.total_elapsed_s == pytest.approx(12030, abs=1)
    assert r.moving_s[-1] == pytest.approx(11430, abs=EDGE_S)
    assert r.distance_m[-1] == pytest.approx(9000, abs=1)
    (km1, e1, m1), (km2, e2, m2) = r.kilometres[:2]
    assert km1 == 1000 and e1 == pytest.approx(1650, abs=1)
    assert m1 == pytest.approx(1650, abs=EDGE_S)
    assert km2 == 2000 and e2 == pytest.approx(3900, abs=1)
    assert m2 == pytest.approx(3300, abs=EDGE_S)
    assert len(r.kilometres) == 9
    (stop,) = r.stops
    assert stop.distance_m == pytest.approx(1500, abs=REPLAY_STEP_M)
    assert stop.duration_s == pytest.approx(600, abs=EDGE_S) and not stop.gap
    assert stop.start_elapsed_s == pytest.approx(2475, abs=EDGE_S)


def test_during_a_stop_the_clock_runs_and_the_distance_stays() -> None:
    r = clock(with_stop())
    assert all(b >= a for a, b in zip(r.distance_m, r.distance_m[1:], strict=False))
    assert all(b >= a for a, b in zip(r.elapsed_s, r.elapsed_s[1:], strict=False))
    stopped = [
        i
        for i in range(1, len(r.elapsed_s))
        if r.elapsed_s[i] - r.elapsed_s[i - 1] >= STOP_MIN_S
    ]
    assert stopped, "the stop starts and ends at a sample"
    for i in stopped:
        assert r.distance_m[i] - r.distance_m[i - 1] < 1
        assert r.moving_s[i] == pytest.approx(r.moving_s[i - 1], abs=1)
    # Moving on, a sample once 25 m are reached (every 14 steps of 2 m here):
    # 9 km gives about 320, plus the stop's start and end.
    assert 300 <= len(r.elapsed_s) <= 380


def test_a_recording_gap_between_source_segments() -> None:
    north = np.arange(0.0, 2000.0 + 1e-9, 2.0)
    time = north / 2 * 1.8  # flat, 1.8 s per 2 m
    time[north > 1000] += 3600  # an hour without points
    segment = [0 if d <= 1000 else 1 for d in north]
    track = make_track(
        LAT0 + north * DEG_PER_METRE, None, np.full(len(north), 500.0), time, segment
    )
    r = clock(track)
    (gap,) = r.stops
    assert gap.gap and gap.duration_s == pytest.approx(3600 + 1.8, abs=1)
    assert gap.distance_m == pytest.approx(1000, abs=1)
    assert r.total_elapsed_s == pytest.approx(3600 + 1800, abs=1)


def test_unknown_without_timestamps() -> None:
    track = hike(with_time=False)
    assert replay(track, analyse(track, AnalysisParams())) is None
