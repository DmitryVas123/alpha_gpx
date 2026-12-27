"""Pace along the way (Phase 24.1, ADR-054).

The hike of ``test_pacing``: 9 km, the first third up 10 %, the middle flat,
the last third down 10 %, every step at its DIN 33466 standard time
(4950 s, 2700 s, 3780 s per third), so every speed factor is 1.

With the last third walked at 0.8 of that speed, it takes 3780 / 0.8 =
4725 s. The walk's factor is then (4950 + 2700 + 3780) / (4950 + 2700 +
4725) = 11430 / 12375 = 0.9236, and against it the first two thirds have
the ratio 1 / 0.9236 = 1.083 (faster than this walk's own average for the
terrain) and the last third 0.8 / 0.9236 = 0.866 (slower). Only the bins
within half a window of the 6 km mark mix both.
"""

import itertools

import pytest

from alpha.domain.analysis import AnalysisParams, analyse
from alpha.domain.pacing import (
    PACE_ALONG_CHANCE,
    PACE_WINDOW_M,
    PaceAlong,
    PacingParams,
    along_positions,
    moving_along,
    pace_along,
    pacing,
)
from alpha.domain.track import Track
from tests.unit.test_pacing import REL, hike


def along(track: Track, params: PacingParams | None = None) -> PaceAlong | None:
    return pace_along(track, analyse(track, AnalysisParams()), params)


def ratio_at(a: PaceAlong, metres: float) -> float | None:
    i = next(i for i, e in enumerate(a.end_distance_m) if e > metres)
    return a.ratios[i]


def test_a_walk_at_one_pace_is_usual_everywhere() -> None:
    a = along(hike())
    assert a is not None and a.window_m == PACE_WINDOW_M
    assert a.walk_factor == pytest.approx(1.0, rel=REL)
    assert all(f == pytest.approx(1.0, abs=0.01) for f in a.factors)
    assert set(a.paces) == {"usual"}
    assert a.runs() == () and a.distance_m("slower") == 0


def test_a_slower_last_third_against_the_walks_own_pace() -> None:
    a = along(hike(slow_last_third=0.8))
    assert a is not None
    assert a.walk_factor == pytest.approx(11430 / 12375, rel=REL)
    assert ratio_at(a, 1500) == pytest.approx(12375 / 11430, rel=REL)
    assert ratio_at(a, 7500) == pytest.approx(0.8 * 12375 / 11430, rel=REL)
    # Faster up to about 6 km, slower after; the mixed windows lie within
    # half a window of the change.
    (faster, f0, f1), (slower, s0, s1) = a.runs()
    assert (faster, slower) == ("faster", "slower")
    assert f0 == 0 and s1 == pytest.approx(9000, rel=REL)
    assert 6000 - PACE_WINDOW_M / 2 <= f1 <= s0 <= 6000 + PACE_WINDOW_M / 2
    assert a.distance_m("faster") == pytest.approx(f1)
    low, high = PACE_ALONG_CHANCE
    assert low < 1 < high


def test_pacing_carries_it() -> None:
    t = hike(slow_last_third=0.8)
    p = pacing(t, analyse(t, AnalysisParams()))
    assert p is not None and p.along == along(t)


def test_a_stop_does_not_change_the_pace() -> None:
    plain, stopped = along(hike()), along(hike(stop_at_m=4500))
    assert plain is not None and stopped is not None
    assert stopped.factors == pytest.approx(plain.factors, rel=0.01)


def test_unknown_without_time_or_elevation() -> None:
    assert along(hike(with_time=False)) is None
    assert along(hike(with_ele=False)) is None
    t = hike(with_ele=False)
    p = pacing(t, analyse(t, AnalysisParams()))
    assert p is not None and p.along is None


def test_another_window_is_not_classified() -> None:
    a = along(hike(slow_last_third=0.8), PacingParams(window_m=1000))
    default = along(hike(slow_last_third=0.8))
    assert a is not None and default is not None and a.window_m == 1000
    assert set(a.paces) == {None} and a.runs() == ()
    # A wider window mixes the change over more of the way.
    assert ratio_at(a, 5800) != ratio_at(default, 5800)


def test_the_window_is_checked() -> None:
    for bad in (99.0, 5001.0):
        with pytest.raises(ValueError, match="window_m"):
            PacingParams(window_m=bad)


# --- time against distance (Phase 24.2) -------------------------------------------


def test_positions_end_at_the_length() -> None:
    assert along_positions(120) == (0, 50, 100, 120)
    assert along_positions(100) == (0, 50, 100)
    with pytest.raises(ValueError):
        along_positions(0)


def test_moving_time_along_a_stretch_scaled_to_its_length() -> None:
    # The first third climbs at 3.3 s per 2 m: 4950 s for 3 km, 2475 s at
    # half. Measured as a stretch of 1500 m, the walk's 3 km are scaled to
    # it: 4950 s at 1500 m, 2475 s at 750 m.
    t = hike()
    analysis = analyse(t, AnalysisParams())
    times = moving_along(t, analysis, 0.0, 3000.0, 1500.0)
    assert times is not None and len(times) == len(along_positions(1500))
    assert times[0] == 0
    assert times[15] == pytest.approx(2475, rel=REL)
    assert times[-1] == pytest.approx(4950, rel=REL)
    assert all(b >= a for a, b in itertools.pairwise(times))
    # From 3 km, the flat third: 2700 s.
    flat = moving_along(t, analysis, 3000.0, 6000.0, 3000.0)
    assert flat is not None and flat[-1] == pytest.approx(2700, rel=REL)
    assert (
        moving_along(
            hike(with_time=False), analyse(hike(with_time=False)), 0, 3000, 3000
        )
        is None
    )
