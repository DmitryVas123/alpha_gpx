"""Lines of all tracks (Phase 21, ADR-049): even spacing along the way."""

import numpy as np
import pytest

from alpha.domain.geodesy import geodesic_distances_m
from alpha.domain.geometry import LinePart, track_lines
from tests.helpers import DEG_PER_METRE, LAT0, LON0, line_track, make_track


def _gaps(part: LinePart) -> np.ndarray:
    return geodesic_distances_m(
        part.lat_deg[:-1], part.lon_deg[:-1], part.lat_deg[1:], part.lon_deg[1:]
    )


def test_points_every_spacing_with_both_ends() -> None:
    # 1010 m due north: 0, 25, ..., 1000 m (41 points), then the end at 1010 m.
    track = line_track(5.0, 1010.0)
    lines = track_lines(track, spacing_m=25.0)
    (part,) = lines.parts
    assert lines.point_count == 42
    gaps = _gaps(part)
    assert gaps[:-1] == pytest.approx(np.full(40, 25.0), abs=0.05)
    assert gaps[-1] == pytest.approx(10.0, abs=0.05)
    assert part.lat_deg[0] == track.lat_deg[0]
    assert part.lat_deg[-1] == pytest.approx(track.lat_deg[-1])


@pytest.mark.parametrize("recorded_every_m", [0.6, 3.0, 15.0])
def test_the_recording_interval_does_not_change_the_line(
    recorded_every_m: float,
) -> None:
    # The reference data has 0.6 m to 15 m between points (CLAUDE.md §5).
    (part,) = track_lines(line_track(recorded_every_m, 900.0), 50.0).parts
    assert len(part.lat_deg) == 19  # 0, 50, ..., 900 m
    expected = LAT0 + np.arange(19) * 50.0 * DEG_PER_METRE
    assert part.lat_deg == pytest.approx(expected, abs=0.05 * DEG_PER_METRE)


def test_source_segments_stay_apart() -> None:
    # Two 100 m pieces 1 km apart: no point on the 1 km between them.
    north = [0.0, 50.0, 100.0, 1100.0, 1150.0, 1200.0]
    lat = [LAT0 + m * DEG_PER_METRE for m in north]
    track = make_track(lat, [LON0] * 6, segment=[0, 0, 0, 1, 1, 1])
    first, second = track_lines(track, 25.0).parts
    assert len(first.lat_deg) == len(second.lat_deg) == 5
    assert first.lat_deg.max() == pytest.approx(lat[2])
    assert second.lat_deg[0] == lat[3]


def test_duplicate_points_and_a_rest_add_nothing() -> None:
    base = line_track(10.0, 500.0)
    plain = track_lines(base, 25.0)
    # Every point twice, and 40 points jittering 0.5 m at 250 m.
    lat = np.repeat(base.lat_deg, 2)
    i = int(np.searchsorted(lat, LAT0 + 250 * DEG_PER_METRE))
    jitter = lat[i] + np.tile([0.0, 0.5 * DEG_PER_METRE], 20)
    lat = np.concatenate([lat[:i], jitter, lat[i:]])
    noisy = track_lines(make_track(lat.tolist(), [LON0] * len(lat)), 25.0, 1.0)
    assert noisy.point_count == plain.point_count == 21
    assert noisy.parts[0].lat_deg == pytest.approx(
        plain.parts[0].lat_deg, abs=1.0 * DEG_PER_METRE
    )


def test_empty_track_and_single_point() -> None:
    assert track_lines(make_track([]), 25.0).parts == ()
    (part,) = track_lines(make_track([LAT0], [LON0]), 25.0).parts
    assert part.lat_deg.tolist() == [LAT0]
    assert part.lon_deg.tolist() == [LON0]


def test_a_very_short_piece_keeps_both_ends() -> None:
    lat = [LAT0, LAT0 + 0.1 * DEG_PER_METRE]
    (part,) = track_lines(make_track(lat, [LON0, LON0]), 25.0).parts
    assert part.lat_deg == pytest.approx(lat)


def test_spacing_must_be_positive() -> None:
    with pytest.raises(ValueError, match="spacing_m"):
        track_lines(line_track(5.0, 100.0), 0.0)
