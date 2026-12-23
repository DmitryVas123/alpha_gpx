"""Walks over a named stretch (Phase 23.1, ADR-053).

Places in metres east (x) and north (y) of a fixed origin, a point every
10 m. The stretch is the line 0..1000 m due north.
"""

import itertools

import numpy as np
import pytest

from alpha.domain.analysis import analyse
from alpha.domain.named_stretch import (
    PassParams,
    line_length_m,
    passes_over,
    stretch_line,
)
from alpha.domain.profile import cumulative_distance_m
from alpha.domain.stretch import stretch
from alpha.domain.track import Track, take_points
from tests.helpers import make_track
from tests.unit.test_route_groups import north, xy_track

REL = 1e-3


def path(*corners: tuple[float, float]) -> Track:
    """Straight legs between the corners, a point every 10 m."""
    xs: list[float] = []
    ys: list[float] = []
    for (x0, y0), (x1, y1) in itertools.pairwise(corners):
        n = max(round(np.hypot(x1 - x0, y1 - y0) / 10.0), 1)
        t = np.arange(n) / n
        xs.extend(x0 + (x1 - x0) * t)
        ys.extend(y0 + (y1 - y0) * t)
    xs.append(corners[-1][0])
    ys.append(corners[-1][1])
    return xy_track(np.array(xs), np.array(ys))


LINE = north(0, 1000)


def test_a_walk_along_the_stretch_passes_once() -> None:
    walk = north(-500, 1500)
    (only,) = passes_over(LINE, walk, 0.0)
    assert (only.first_point, only.last_point) == (50, 150)
    assert only.from_m == pytest.approx(500, rel=REL)
    assert only.to_m == pytest.approx(1500, rel=REL)
    assert only.walk_on_line == pytest.approx(1.0)
    assert only.line_on_walk == pytest.approx(1.0)


def test_noise_at_the_edge_of_the_reach_does_not_cut_the_pass() -> None:
    # One point 20 m before the start and one 80 m before the end lie just
    # outside the 100 m reach (GPS noise): the pass still runs from the
    # point at the start to the point at the end, not from the edge.
    y = np.arange(-500.0, 1500.0 + 1e-9, 10.0)
    x = np.zeros_like(y)
    x[y == -20.0] = 100.0  # hypot(100, 20) = 102 m from the start
    x[y == 920.0] = 70.0  # hypot(70, 80) = 106 m from the end
    (only,) = passes_over(LINE, xy_track(x, y), 0.0)
    assert (only.first_point, only.last_point) == (50, 150)


def test_a_walk_that_joins_from_the_side_passes() -> None:
    # Comes in from the west, turns north at the start.
    assert len(passes_over(LINE, path((-800, 0), (0, 0), (0, 1400)), 0.0)) == 1


def test_a_walk_the_other_way_does_not_pass() -> None:
    assert passes_over(LINE, north(1500, -500), 0.0) == ()


def test_a_parallel_walk_does_not_pass() -> None:
    assert passes_over(LINE, north(-500, 1500, east=120.0), 0.0) == ()


def test_half_of_the_stretch_is_not_a_pass() -> None:
    assert passes_over(LINE, north(500, 1500), 0.0) == ()
    assert passes_over(LINE, north(-500, 500), 0.0) == ()


def test_a_detour_from_the_stretch_is_not_a_pass() -> None:
    # Halfway, 300 m east and back: 600 m of 1600 m off the stretch.
    walk = path((0, -200), (0, 500), (300, 500), (0, 500), (0, 1200))
    assert passes_over(LINE, walk, 0.0) == ()


def test_a_shortcut_across_the_middle_is_not_a_pass() -> None:
    # A stretch with a bend: north 500 m, then east 500 m. The walk cuts
    # the corner from 300 m north to 300 m east of the bend.
    line = path((0, 0), (0, 500), (500, 500))
    walk = path((0, -200), (0, 200), (300, 500), (700, 500))
    assert passes_over(line, walk, 0.0) == ()
    assert len(passes_over(line, path((0, -200), (0, 500), (700, 500)), 0.0)) == 1


def test_a_lap_passes_twice() -> None:
    # Up the stretch, back down 400 m to the east, and up the stretch again.
    lap = ((0, -200), (0, 1200), (400, 1200), (400, -200), (0, -200), (0, 1200))
    passes = passes_over(LINE, path(*lap), 0.0)
    assert len(passes) == 2
    assert passes[0].last_point < passes[1].first_point


def test_a_walk_far_away_does_not_pass() -> None:
    assert passes_over(LINE, north(-500, 1500, east=50_000.0), 0.0) == ()


def test_a_walk_of_one_point_does_not_pass() -> None:
    assert passes_over(LINE, take_points(north(0, 100), 0, 0), 0.0) == ()


def test_a_short_stretch_is_refused() -> None:
    with pytest.raises(ValueError, match="at least 200 m"):
        passes_over(north(0, 150), north(-500, 1500), 0.0)


def test_the_line_length() -> None:
    assert line_length_m(LINE, 0.0) == pytest.approx(1000, rel=REL)


@pytest.mark.parametrize(
    "bad",
    [
        {"max_distance_m": 0.0},
        {"end_distance_m": -1.0},
        {"min_share": 0.0},
        {"min_share": 1.1},
        {"direction_share": 0.5},
        {"direction_min_steps": 0},
        {"min_along_share": 1.5},
        {"min_length_m": 150.0},
    ],
)
def test_bad_params_are_refused(bad: dict[str, float]) -> None:
    with pytest.raises(ValueError):
        PassParams(**bad)  # type: ignore[arg-type]


# --- the saved line -------------------------------------------------------------


def test_the_saved_line_is_widened_to_whole_bins() -> None:
    y = np.arange(0.0, 2000.0 + 1e-9, 10.0)
    base = xy_track(np.zeros(len(y)), y)
    track = make_track(base.lat_deg, base.lon_deg, ele=1000 + 0.05 * y, time=y)
    analysis = analyse(track)
    line = stretch_line(track, analysis, 520.0, 760.0)
    # Bins 10..15 of 50 m (500..800 m): from the last point at or before the
    # first bin's start to the first point at or after the last bin's end.
    chosen = stretch(track, analysis, 520.0, 760.0)
    distance = cumulative_distance_m(track, analysis.params.distance_min_step_m)
    first = int(np.flatnonzero(distance <= chosen.start_distance_m)[-1])
    last = int(np.flatnonzero(distance >= chosen.end_distance_m)[0])
    assert 49 <= first <= 50 and 80 <= last <= 81
    assert line.point_count == last - first + 1
    assert line.lat_deg[0] == track.lat_deg[first]
    assert line.lat_deg[-1] == track.lat_deg[last]


def test_take_points_keeps_everything_of_the_points() -> None:
    y = np.arange(0.0, 101.0, 10.0)
    base = xy_track(np.zeros(len(y)), y)
    track = make_track(
        base.lat_deg, base.lon_deg, ele=y, time=y, segment=[0] * 5 + [1] * 6
    )
    part = take_points(track, 3, 7)
    assert part.point_count == 5
    assert part.ele_raw_m.tolist() == [30, 40, 50, 60, 70]
    assert part.time_utc_s.tolist() == [30, 40, 50, 60, 70]
    assert part.source_segment.tolist() == [0, 0, 1, 1, 1]
    assert (part.name, part.kind) == (track.name, track.kind)
    assert take_points(track, -3, 99).point_count == track.point_count
