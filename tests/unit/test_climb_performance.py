"""One walk up one climb (Phase 16.3): times, rate, and speed factor on a
hand-made climb with a stop on it."""

import numpy as np
import pytest

from alpha.domain.analysis import AnalysisParams, analyse
from alpha.domain.climb_performance import (
    ClimbAttempt,
    against_reference,
    climb_attempt,
)
from alpha.domain.climbs import Direction
from alpha.domain.scenarios import (
    DIN_33466_STANDARD,
    ScenarioInputs,
    din33466_breakdown,
)
from alpha.domain.track import ElevationSource, Track, TrackKind
from tests.helpers import DEG_PER_METRE, LAT0, make_track


def hill(stop_s: float = 0.0, timed: bool = True) -> Track:
    """500 m flat, 1 km north at 20 % (+200 m) at 1 m/s with a stop of
    ``stop_s`` halfway up, then 1 km down at 20 %: a point every 10 m."""
    d = np.arange(0.0, 2501.0, 10.0)
    ele = np.where(
        d <= 500,
        600.0,
        np.where(d <= 1500, 600 + 0.2 * (d - 500), 800 - 0.2 * (d - 1500)),
    )
    time = d / 1.0 + np.where(d > 1000, stop_s, 0.0)
    if stop_s:  # standing still at the 1000 m point
        k = int(np.searchsorted(d, 1000.0))
        extra = np.arange(10.0, stop_s, 10.0)
        d = np.insert(d, k + 1, np.full(len(extra), 1000.0))
        ele = np.insert(ele, k + 1, np.full(len(extra), 700.0))
        time = np.insert(time, k + 1, 1000.0 + extra)
    return make_track(
        LAT0 + d * DEG_PER_METRE,
        ele=ele,
        time=time if timed else None,
        kind=TrackKind.ACTIVITY,
        elevation_source=ElevationSource.GPS,
    )


def up_index(track: Track) -> tuple[int, int]:
    a = analyse(track, AnalysisParams())
    ups = [k for k, c in enumerate(a.climbs) if c.direction is Direction.UP]
    downs = [k for k, c in enumerate(a.climbs) if c.direction is Direction.DOWN]
    return ups[0], downs[0]


def test_moving_time_leaves_out_the_stop_and_elapsed_keeps_it() -> None:
    track = hill(stop_s=600.0)
    analysis = analyse(track, AnalysisParams())
    up, _ = up_index(track)
    a = climb_attempt(7, track, analysis, up, score=0.9)
    assert (a.track_id, a.climb_index, a.score) == (7, up, 0.9)
    assert a.gain_m == pytest.approx(200.0, abs=2)
    assert a.moving_s == pytest.approx(1000.0, abs=20)
    assert a.elapsed_s == pytest.approx(1600.0, abs=20)
    assert a.rate_m_h == pytest.approx(200 / 1000 * 3600, rel=0.03)
    # DIN for 1 km and +200 m: vertical 40 min, horizontal 15 min.
    din = din33466_breakdown(ScenarioInputs(1000.0, 200.0, 0.0), DIN_33466_STANDARD)
    assert a.din_moving_s == pytest.approx(din.moving_s, rel=0.03)
    assert a.speed_factor == pytest.approx(din.moving_s / 1000.0, rel=0.04)


def test_a_plan_has_no_times_on_its_climb() -> None:
    track = hill(timed=False)
    analysis = analyse(track, AnalysisParams())
    up, _ = up_index(track)
    a = climb_attempt(1, track, analysis, up)
    assert a.moving_s is None and a.elapsed_s is None
    assert a.rate_m_h is None and a.speed_factor is None
    assert a.din_moving_s is not None  # the climb itself is known


def test_a_descent_is_not_a_climb_attempt() -> None:
    track = hill()
    analysis = analyse(track, AnalysisParams())
    _, down = up_index(track)
    with pytest.raises(ValueError, match="uphill"):
        climb_attempt(1, track, analysis, down)


def test_walks_are_set_against_the_reference_climb_at_their_own_pace() -> None:
    # The reference: 3600 s moving, 5400 s standard (x1.5). Another walk's
    # section of the same climb is shorter: 3000 s moving, 4800 s standard
    # (x1.6). At x1.6 the reference's climb takes 5400 / 1.6 = 3375 s, 225 s
    # less; 1.5 / 1.6 = 0.94 is within 0.91-1.10. Its raw time, 600 s less
    # (0.83), compared climbs of different size.
    ref = ClimbAttempt(1, 0, 1.0, 3000.0, 700.0, 3600.0, 4000.0, 5400.0)
    other = ClimbAttempt(2, 0, 0.86, 2600.0, 600.0, 3000.0, 3300.0, 4800.0)
    vs, beyond = against_reference(other, ref)
    assert vs == pytest.approx(-225.0)
    assert beyond is False
    assert against_reference(ref, ref) == (None, None)
    untimed = ClimbAttempt(3, 0, 0.9, 2600.0, 600.0, None, None, 4800.0)
    assert against_reference(untimed, ref) == (None, None)
