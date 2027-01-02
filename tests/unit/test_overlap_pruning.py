"""The pruned point-to-line check (Phase 20.3) gives the same answer as
measuring every piece."""

import itertools

import numpy as np
import pytest

from alpha.domain.overlap import _within


def brute_force(
    points: np.ndarray, lines: list[np.ndarray], limit: float
) -> np.ndarray:
    hit = np.zeros(len(points), dtype=bool)
    for line in lines:
        if len(line) == 1:
            hit |= np.hypot(*(points - line[0]).T) <= limit
            continue
        for a, b in itertools.pairwise(line):
            d = b - a
            t = np.clip(((points - a) @ d) / max(float(d @ d), 1e-12), 0.0, 1.0)
            near = a + t[:, None] * d
            hit |= np.hypot(*(points - near).T) <= limit
    return hit


@pytest.mark.parametrize("seed", range(20))
def test_same_answer_as_measuring_every_piece(seed: int) -> None:
    rng = np.random.default_rng(seed)

    # Wandering lines of 25 m steps, partly near each other, partly not.
    def walk(n: int, start: tuple[float, float]) -> np.ndarray:
        heading = np.cumsum(rng.normal(0, 0.3, n))
        steps = 25 * np.column_stack([np.cos(heading), np.sin(heading)])
        path = np.asarray(start) + np.concatenate([[[0.0, 0.0]], np.cumsum(steps, 0)])
        return np.asarray(path, dtype=np.float64)

    def anywhere(half_width: float) -> tuple[float, float]:
        x, y = rng.uniform(-half_width, half_width, 2)
        return float(x), float(y)

    points = walk(int(rng.integers(1, 400)), (0.0, 0.0))
    lines = [walk(int(rng.integers(1, 300)), anywhere(300))]
    lines.append(walk(0, anywhere(100)))  # a single point
    for limit in (10.0, 50.0, 200.0):
        assert np.array_equal(
            _within(points, lines, limit), brute_force(points, lines, limit)
        )


def test_a_point_exactly_at_the_limit_counts() -> None:
    line = np.array([[0.0, 0.0], [100.0, 0.0]])
    points = np.array([[50.0, 50.0], [50.0, 50.000001], [150.0, 0.0]])
    assert _within(points, [line], 50.0).tolist() == [True, False, True]
