"""A stretch chosen on the profile (Phase 20.2, ADR-048).

The hike: 1 km due north, a point every 10 m and 10 s (1 m/s, always
moving). The first 500 m are flat at 1000 m, the last 500 m climb 10 % to
1050 m. Bins are 50 m, so bin k covers k*50..(k+1)*50 m (the fixture's
metres per degree differ from the geodesic distance by about 2e-5).
"""

import numpy as np
import pytest

from alpha.domain.analysis import analyse
from alpha.domain.pacing import pacing
from alpha.domain.quality import WarningCode
from alpha.domain.stretch import stretch
from alpha.domain.track import Track
from tests.helpers import DEG_PER_METRE, LAT0, make_track

REL = 1e-3


def hike(with_time: bool = True, spike_at_m: float | None = None) -> Track:
    north = np.arange(0.0, 1000.0 + 1e-9, 10.0)
    ele = 1000 + np.where(north <= 500, 0.0, (north - 500) * 0.1)
    if spike_at_m is not None:  # one point 80 m too high: 8 m/s up and down
        ele = ele + np.where(np.isclose(north, spike_at_m), 80.0, 0.0)
    time = north * 1.0 if with_time else None
    return make_track(LAT0 + north * DEG_PER_METRE, ele=ele, time=time)


def test_the_stretch_is_widened_to_whole_bins() -> None:
    track = hike()
    s = stretch(track, analyse(track), 520.0, 760.0)
    assert (s.first_bin, s.last_bin) == (10, 15)
    assert s.start_distance_m == pytest.approx(500, rel=REL)
    assert s.end_distance_m == pytest.approx(800, rel=REL)
    assert (s.requested_from_m, s.requested_to_m) == (520.0, 760.0)


def test_values_on_the_climb_by_hand() -> None:
    # 500..800 m: 300 m at 10 %, 1000 -> 1030 m, 300 s, all moving.
    track = hike()
    s = stretch(track, analyse(track), 520.0, 760.0)
    assert s.distance_m == pytest.approx(300, rel=REL)
    assert s.ele_start_m == pytest.approx(1000, abs=0.01)
    assert s.ele_end_m == pytest.approx(1030, abs=0.01)
    assert s.net_change_m == pytest.approx(30, abs=0.01)
    assert s.average_gradient_percent == pytest.approx(10, rel=REL)
    assert s.ascent_m == pytest.approx(30, abs=0.01)
    assert s.descent_m == pytest.approx(0, abs=0.01)
    assert s.min_elevation_m == pytest.approx(1000, abs=0.01)
    assert s.max_elevation_m == pytest.approx(1030, abs=0.01)
    assert s.steepest_up_percent == pytest.approx(10, rel=REL)
    assert s.steepest_down_percent is None
    assert s.elapsed_s == pytest.approx(300, rel=REL)
    assert s.moving_s == pytest.approx(300, rel=REL)
    assert s.not_moving_s == pytest.approx(0, abs=1)
    assert s.speed_m_s == pytest.approx(1.0, rel=REL)
    assert s.ascent_m_h == pytest.approx(360, rel=REL)  # 30 m in 300 s
    assert s.warnings == ()


def test_the_whole_track_gives_the_summary() -> None:
    # Noisy elevation and two source segments: the stretch over everything
    # keeps the summary's definitions exactly.
    rng = np.random.default_rng(7)
    north = np.arange(0.0, 2000.0 + 1e-9, 5.0)
    ele = 1000 + 0.05 * north + rng.normal(0, 2.0, len(north))
    segment = [0 if d < 1200 else 1 for d in north.tolist()]
    track = make_track(
        LAT0 + north * DEG_PER_METRE, ele=ele, time=north / 1.2, segment=segment
    )
    a = analyse(track)
    s = stretch(track, a, 0.0, a.profile[-1].end_distance_m)
    assert s.distance_m == pytest.approx(a.summary.distance_m)
    assert s.ascent_m == pytest.approx(a.summary.ascent_m, abs=1e-9)
    assert s.descent_m == pytest.approx(a.summary.descent_m, abs=1e-9)
    assert s.min_elevation_m == a.summary.min_elevation_m
    assert s.max_elevation_m == a.summary.max_elevation_m
    p = pacing(track, a)
    assert p is not None and s.moving_s == pytest.approx(p.moving_s)


def test_a_cut_inside_a_climb_uses_the_interpolated_elevation() -> None:
    # 500..550 m (bin 10) alone: 5 m up, above the 3 m threshold.
    track = hike()
    s = stretch(track, analyse(track), 510.0, 540.0)
    assert (s.first_bin, s.last_bin) == (10, 10)
    assert s.ascent_m == pytest.approx(5, abs=0.01)


def test_a_planned_route_has_no_time() -> None:
    track = hike(with_time=False)
    s = stretch(track, analyse(track), 0.0, 1000.0)
    assert s.elapsed_s is None and s.moving_s is None
    assert s.speed_m_s is None and s.ascent_m_h is None and s.not_moving_s is None
    assert s.ascent_m == pytest.approx(50, abs=0.01)


def test_only_the_warnings_inside_the_stretch() -> None:
    track = hike(spike_at_m=200.0)
    a = analyse(track)
    assert any(w.code is WarningCode.ELEVATION_SPIKE_DETECTED for w in a.warnings)
    # The spike point is the edge of bins 3 and 4: both rise or fall 80 m in
    # 50 m (160 %), so they are gradient outliers as well.
    inside = stretch(track, a, 100.0, 300.0)
    assert {(w.code, w.count) for w in inside.warnings} == {
        (WarningCode.ELEVATION_SPIKE_DETECTED, 2),
        (WarningCode.GRADIENT_OUTLIER, 2),
    }
    assert stretch(track, a, 500.0, 1000.0).warnings == ()


@pytest.mark.parametrize(
    ("start", "end"),
    [(300.0, 300.0), (400.0, 300.0), (-1.0, 300.0), (0.0, 5000.0), (float("nan"), 1.0)],
)
def test_bad_ranges_are_refused(start: float, end: float) -> None:
    track = hike()
    with pytest.raises(ValueError):
        stretch(track, analyse(track), start, end)


def test_a_track_without_profile_is_refused() -> None:
    track = make_track([LAT0], ele=[1000.0])
    with pytest.raises(ValueError, match="no profile"):
        stretch(track, analyse(track), 0.0, 1.0)
