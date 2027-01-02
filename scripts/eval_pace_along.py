"""Pace along the way (Phase 24.1, ADR-054): which window, and which range
is noise alone?

Invented loops only (no personal data): 6-16 km with one or two hills
(``synthetic_hikes.invented_path``). Each walk is timed by DIN 33466 applied
to every step at 1.2 to 1.6 times the standard speeds (one factor per walk,
flat and climbing alike, so the pace for the terrain really is the same
everywhere), times a day factor (lognormal, sigma 0.06), times a known
pace along the way. At the standard speeds themselves a 28 % climb is
walked at about 0.3 m/s, the moving threshold (ADR-007), and would count
as stopped: a limit of the moving time, not of the pace along the way.

-   ``steady``: the same pace everywhere: every ratio should be 1, so their
    spread is what GPS noise (~3 m), barometer noise (~0.3 m), stops
    (2-4, from the generator), and the moving threshold give;
-   ``slow-20`` and ``slow-10``: one kilometre, somewhere after the first,
    walked 20 % or 10 % slower (time x 1.25, x 1.11).

Each walk is sampled every 5 s and analysed as an activity; ``pace_along``
then gives each 50 m bin's ratio to the walk's own factor, for each window.
Reported per window: the ratios of the steady walks (percentiles; the
5-95 % range is the band the page leaves uncoloured), the share of a
steady walk outside that band, the same without climbs steeper than 20 %
(where slow climbing can fall under the moving threshold, ADR-007), and
for the slow kilometre whether its lowest ratio falls below the band
(found), how deep it gets, and how many metres outside the kilometre are
below the band (spill).

    python scripts/eval_pace_along.py --walks 30 --seed 1
"""

import argparse
import math
import sys
from collections.abc import Sequence
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from synthetic_hikes import (
    GEOD,
    Path3,
    _hysteresis_steps,
    invented_path,
    sample_points,
)

from alpha.domain.analysis import analyse
from alpha.domain.pacing import PacingParams, pace_along
from alpha.domain.track import ElevationSource, Inference, Track, TrackKind

WINDOWS = (100.0, 250.0, 500.0, 1000.0)  # 250 m: PACE_WINDOW_M
KINDS = {"steady": 1.0, "slow-20": 1.25, "slow-10": 1 / 0.9}
H, U, D = 4000.0, 300.0, 500.0  # DIN 33466 standard speeds, m/h


def timed(
    p: Path3, slow_from_m: float, slow_time: float, day: float
) -> tuple[np.ndarray, float]:
    """Moving seconds at every point: DIN 33466 per step, x ``day``, and x
    ``slow_time`` on the kilometre from ``slow_from_m``; and the length."""
    _, _, d = GEOD.inv(p.lon[:-1], p.lat[:-1], p.lon[1:], p.lat[1:])
    d = np.asarray(d)
    dz = _hysteresis_steps(p.ele)
    up, down = np.clip(dz, 0, None), np.clip(-dz, 0, None)
    h = d / H * 3600
    v = (up / U + down / D) * 3600
    step = (np.maximum(h, v) + np.minimum(h, v) / 2) * day
    along = np.cumsum(d) - d / 2
    slow = (along >= slow_from_m) & (along < slow_from_m + 1000)
    step = np.where(slow, step * slow_time, step)
    return np.concatenate([[0.0], np.cumsum(step)]), float(d.sum())


def track_of(points: list[tuple[float, float, float, float]]) -> Track:
    la, lo, el, t = (np.array(c) for c in zip(*points, strict=True))
    return Track(
        "synthetic",
        TrackKind.ACTIVITY,
        Inference.USER,
        ElevationSource.GPS,
        Inference.USER,
        "synthetic-hiking",
        la,
        lo,
        el,
        t,
        np.zeros(len(la), dtype=np.int32),
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--walks", type=int, default=30, help="per kind")
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args(argv)
    rng = np.random.default_rng(args.seed)

    # ratios[kind][window] -> list of (mids scaled to the true path, ratios,
    # slow kilometre start on the true path or None)
    runs: dict[str, dict[float, list[tuple[np.ndarray, np.ndarray, float]]]] = {
        k: {w: [] for w in WINDOWS} for k in KINDS
    }
    steep: dict[float, list[np.ndarray]] = {w: [] for w in WINDOWS}
    for kind, slow_time in KINDS.items():
        for _ in range(args.walks):
            p = invented_path(rng)
            day = math.exp(rng.normal(0, 0.06)) / rng.uniform(1.2, 1.6)
            _, _, d = GEOD.inv(p.lon[:-1], p.lat[:-1], p.lon[1:], p.lat[1:])
            length = float(np.sum(d))
            slow_from = float(rng.uniform(1000, length - 2000))
            moving_at, _ = timed(p, slow_from, slow_time, day)
            points, _ = sample_points(p, moving_at, 5.0, rng)
            track = track_of(points)
            analysis = analyse(track)
            measured = analysis.profile[-1].end_distance_m
            for window in WINDOWS:
                along = pace_along(track, analysis, PacingParams(window_m=window))
                assert along is not None
                mids = (np.array(along.start_distance_m) + along.end_distance_m) / 2
                ratios = np.array([np.nan if r is None else r for r in along.ratios])
                runs[kind][window].append((mids * length / measured, ratios, slow_from))
                if kind == "steady":
                    steep[window].append(
                        np.array(
                            [(b.gradient_percent or 0.0) > 20 for b in analysis.profile]
                        )
                    )

    print(
        f"{args.walks} invented loops per kind, seed {args.seed}; ratio = the "
        "window's speed factor / the walk's\n"
    )
    for window in WINDOWS:
        steady = np.concatenate([r for _, r, _ in runs["steady"][window]])
        steady = steady[np.isfinite(steady)]
        p1, p5, p10, p90, p95, p99 = np.percentile(steady, [1, 5, 10, 90, 95, 99])
        flat = np.concatenate(
            [
                r[~st]
                for (_, r, _), st in zip(
                    runs["steady"][window], steep[window], strict=True
                )
            ]
        )
        f5, f95 = np.nanpercentile(flat, [5, 95])
        outside = [
            float(np.mean((r[np.isfinite(r)] < p5) | (r[np.isfinite(r)] > p95)))
            for _, r, _ in runs["steady"][window]
        ]
        print(
            f"window {window:.0f} m: steady 5-95 % {p5:.3f}-{p95:.3f} "
            f"(1-99 % {p1:.3f}-{p99:.3f}, 10-90 % {p10:.3f}-{p90:.3f}; "
            f"without climbs > 20 %: {f5:.3f}-{f95:.3f}); a steady walk outside "
            f"5-95 %: median {np.median(outside):.1%}, max {max(outside):.1%}"
        )
        for kind in ("slow-20", "slow-10"):
            found, lowest, spill = 0, [], []
            for mids, r, start in runs[kind][window]:
                inside = (mids >= start) & (mids < start + 1000)
                low = float(np.nanmin(r[inside]))
                lowest.append(low)
                found += low < p5
                spill.append(50.0 * float(np.sum(~inside & (r < p5))))
            print(
                f"  {kind}: found {found}/{len(lowest)}, lowest median "
                f"{np.median(lowest):.3f}, slower outside the km: median "
                f"{np.median(spill):.0f} m, 90 % {np.percentile(spill, 90):.0f} m"
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
