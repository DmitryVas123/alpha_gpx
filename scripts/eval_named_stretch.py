"""How well does a named stretch (Phase 23.1, ADR-053) find the walks over it?

Invented places only (no personal data). Each place has a core line of
1.2-3 km: three legs with bends of 60-110 degrees, winding by up to 40 m,
over rolling ground (gradients up to about 25 %). The stretch is saved from
the first walk (``as-saved``) at the core's distances, as the page would
save it, then every walk of every place is searched for passes:

-   passes expected: ``as-saved`` (the source walk itself, 1),
    ``as-saved-2`` (1), ``other-way-in`` (approached and left from other
    sides, 1), ``twice`` (the core, back on a path 150 m away, the core
    again: 2), ``gap`` (a 4-minute recording gap in the middle: 1);
-   ``corner`` cuts across the first bend, skipping a few per cent of the
    stretch: counted apart, by how much it skips (where the threshold lets a
    corner cut pass);
-   no pass expected: ``reversed``, ``upper-half`` (joins halfway),
    ``lower-half`` (leaves halfway), ``parallel`` (120 m to the side),
    ``cut-middle`` (a shortcut that skips most of the middle leg),
    ``detour`` (from the middle leg, a spur of 30 % of the core there and back,
    to the side away from the stretch).

Every walk is analysed as an activity (GPS noise ~3 m correlated over
~5 min, barometer noise ~0.3 m) and timed by DIN 33466 with the generator's
local pace noise, the same hiker every time. For each ``min_share`` it
reports precision and recall of passes, what was found per kind, and the
piece length against the line's; then the noise floor at the default
threshold (each pass's speed factor against DIN 33466 as a ratio to the
place's median: the "beyond chance" range), and the time to search every
walk for every stretch.

    python scripts/eval_named_stretch.py --places 20 --seed 1
"""

import argparse
import math
import sys
import time
from collections import Counter, defaultdict
from collections.abc import Sequence
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from synthetic_hikes import Path3, _from_xy, sample_points, schedule

from alpha.domain.analysis import Analysis, AnalysisParams, analyse
from alpha.domain.named_stretch import (
    PassParams,
    line_length_m,
    passes_over,
    stretch_line,
)
from alpha.domain.scenarios import (
    DIN_33466_STANDARD,
    ScenarioInputs,
    din33466_breakdown,
)
from alpha.domain.stretch import stretch
from alpha.domain.track import ElevationSource, Inference, Track, TrackKind

EXPECTED = {
    "as-saved": 1,
    "as-saved-2": 1,
    "other-way-in": 1,
    "twice": 2,
    "gap": 1,
    "reversed": 0,
    "upper-half": 0,
    "lower-half": 0,
    "parallel": 0,
    "cut-middle": 0,
    "detour": 0,
}
KINDS = (*EXPECTED, "corner")
TIMED = ("as-saved-2", "other-way-in", "twice")  # the noise floor
STEP_M = 10.0
APPROACH_M = 1500.0


def leg(at: np.ndarray, heading: float, length: float) -> np.ndarray:
    """Points every STEP_M along a straight line from ``at``, without it."""
    s = np.arange(STEP_M, length + 1e-9, STEP_M)
    return np.column_stack(
        [at[0] + s * math.cos(heading), at[1] + s * math.sin(heading)]
    )


def to(at: np.ndarray, target: np.ndarray) -> np.ndarray:
    """A straight leg from ``at`` to ``target``, without ``at``."""
    d = target - at
    return leg(at, math.atan2(d[1], d[0]), float(np.hypot(*d)))


def core_line(rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray, int, int]:
    """Positions (n, 2) every STEP_M, elevations (n,), and the indices of the
    two bends (the middle leg runs between them)."""
    lengths = rng.uniform(400, 1000, 3)
    heading = rng.uniform(0, 2 * math.pi)
    turns = rng.uniform(math.radians(60), math.radians(110), 2) * rng.choice([-1, 1], 2)
    points = [np.zeros(2)]
    bends = []
    for k, length in enumerate(lengths):
        points.extend(leg(points[-1], heading, float(length)))
        if k < 2:
            bends.append(len(points) - 1)
            heading += float(turns[k])
    xy = np.array(points)
    # Winding: a sideways offset that is zero at the bends.
    s = np.arange(len(xy)) * STEP_M
    wiggle = 40 * np.sin(2 * math.pi * s / rng.uniform(250, 450))
    tangent = np.gradient(xy, axis=0)
    normal = np.column_stack([-tangent[:, 1], tangent[:, 0]])
    normal /= np.maximum(np.hypot(*normal.T), 1e-9)[:, None]
    taper = np.ones(len(xy))
    for b in (0, *bends, len(xy) - 1):
        taper *= np.clip(np.abs(np.arange(len(xy)) - b) / 15, 0, 1)
    xy = xy + (wiggle * taper)[:, None] * normal
    grade = 0.12 * np.sin(2 * math.pi * s / rng.uniform(600, 1400)) + rng.uniform(
        -0.08, 0.12
    )
    ele = np.concatenate([[0.0], np.cumsum(grade[1:] * STEP_M)])
    return xy, ele, bends[0], bends[1]


def _distance_to(points: np.ndarray, line: np.ndarray) -> np.ndarray:
    """Distance of each point to the nearest point of ``line`` (metres)."""
    d = points[:, None, :] - line[None, :, :]
    out: np.ndarray = np.hypot(d[..., 0], d[..., 1]).min(axis=1)
    return out


def heading_of(a: np.ndarray, b: np.ndarray) -> float:
    return math.atan2(*(b - a)[::-1])


def walk(
    kind: str, core: np.ndarray, ele: np.ndarray, bends: tuple[int, int]
) -> tuple[np.ndarray, int | None]:
    """Positions and elevations (n, 3) of one walk of ``kind``, and the index
    of the core's middle in it (for the recording gap), if it has one."""
    n = len(core)
    first, last = core[0], core[-1]
    into = heading_of(core[0], core[1])
    out_of = heading_of(core[-2], core[-1])

    def approach(at: np.ndarray, heading: float) -> np.ndarray:
        start = at - APPROACH_M * np.array([math.cos(heading), math.sin(heading)])
        return np.vstack([start, leg(start, heading, APPROACH_M)[:-1]])

    def flat(part: np.ndarray, height: float) -> np.ndarray:
        return np.column_stack([part, np.full(len(part), height)])

    def on_core(a: int, b: int) -> np.ndarray:
        return np.column_stack([core[a:b], ele[a:b]])

    def build(*parts: np.ndarray) -> np.ndarray:
        return np.vstack([p for p in parts if len(p)])

    if kind in ("as-saved", "as-saved-2", "gap", "reversed"):
        a = approach(first, into + 0.6)
        x = leg(last, out_of - 0.7, APPROACH_M)
        out = build(flat(a, ele[0]), on_core(0, n), flat(x, ele[-1]))
        if kind == "reversed":
            return out[::-1], None
        return out, len(a) + n // 2
    if kind == "other-way-in":
        a = approach(first, into - 1.0)
        x = leg(last, out_of + 0.9, APPROACH_M)
        return build(flat(a, ele[0]), on_core(0, n), flat(x, ele[-1])), None
    if kind == "twice":
        a = approach(first, into + 0.6)
        tangent = np.gradient(core, axis=0)
        normal = np.column_stack([-tangent[:, 1], tangent[:, 0]])
        normal /= np.maximum(np.hypot(*normal.T), 1e-9)[:, None]
        back = (core + 150 * normal)[::-1]
        x = leg(last, out_of - 0.7, APPROACH_M)
        return (
            build(
                flat(a, ele[0]),
                on_core(0, n),
                flat(to(last, back[0]), ele[-1]),
                np.column_stack([back, ele[::-1]]),
                flat(to(back[-1], first), ele[0]),
                on_core(0, n),
                flat(x, ele[-1]),
            ),
            None,
        )
    if kind == "upper-half":
        k = n // 2
        a = approach(core[k], heading_of(core[k], core[k + 1]) + 1.3)
        x = leg(last, out_of - 0.7, APPROACH_M)
        return build(flat(a, ele[k]), on_core(k, n), flat(x, ele[-1])), None
    if kind == "lower-half":
        k = n // 2
        a = approach(first, into + 0.6)
        x = leg(core[k], heading_of(core[k - 1], core[k]) + 1.3, APPROACH_M)
        return build(flat(a, ele[0]), on_core(0, k + 1), flat(x, ele[k])), None
    if kind == "parallel":
        tangent = np.gradient(core, axis=0)
        normal = np.column_stack([-tangent[:, 1], tangent[:, 0]])
        normal /= np.maximum(np.hypot(*normal.T), 1e-9)[:, None]
        side = core + 120 * normal
        a = approach(side[0], into + 0.6)
        x = leg(side[-1], out_of - 0.7, APPROACH_M)
        return build(
            flat(a, ele[0]), np.column_stack([side, ele]), flat(x, ele[-1])
        ), None
    if kind in ("corner", "cut-middle"):
        i, j = cut_ends(kind, n, *bends)
        a = approach(first, into + 0.6)
        x = leg(last, out_of - 0.7, APPROACH_M)
        cut = to(core[i], core[j])
        cut_ele = np.linspace(ele[i], ele[j], len(cut) + 1)[1:]
        return build(
            flat(a, ele[0]),
            on_core(0, i + 1),
            np.column_stack([cut, cut_ele]),
            on_core(j + 1, n),
            flat(x, ele[-1]),
        ), None
    if kind == "detour":
        # From the middle of the middle leg, away from the bends, to the side
        # where the spur stays farther from the stretch: a spur that ran back
        # along another leg would really stay on the stretch.
        k = (bends[0] + bends[1]) // 2
        length = 0.3 * n * STEP_M
        side = heading_of(core[k - 1], core[k]) + math.pi / 2
        spur = max(
            (leg(core[k], side, length), leg(core[k], side + math.pi, length)),
            key=lambda p: float(_distance_to(p, core).min()),
        )
        a = approach(first, into + 0.6)
        x = leg(last, out_of - 0.7, APPROACH_M)
        return build(
            flat(a, ele[0]),
            on_core(0, k + 1),
            flat(spur, ele[k]),
            flat(spur[::-1][1:], ele[k]),
            on_core(k, n),
            flat(x, ele[-1]),
        ), None
    raise ValueError(kind)


def cut_ends(kind: str, n: int, b1: int, b2: int) -> tuple[int, int]:
    """Where a cut leaves and rejoins the core. ``corner``: from two thirds
    along the first leg to halfway along the middle leg; ``cut-middle``: from
    two thirds along the first leg to a third along the last."""
    if kind == "corner":
        return b1 - b1 // 3, b1 + (b2 - b1) // 2
    return b1 - b1 // 3, b2 + (n - 1 - b2) // 3


def skipped_share(core: np.ndarray, i: int, j: int) -> float:
    """The share of the core a straight cut from ``i`` to ``j`` skips."""
    cut = float(np.hypot(*(core[j] - core[i])))
    return ((j - i) * STEP_M - cut) / ((len(core) - 1) * STEP_M)


def to_track(
    points: np.ndarray,
    origin: tuple[float, float],
    rng: np.random.Generator,
    gap_at: int | None,
) -> Track:
    x, y, ele = points.T
    lat, lon = _from_xy(x + origin[0], y + origin[1], 46.0, 8.0)
    p = Path3(lat, lon, 1000.0 + ele)
    moving_at, _, _, _ = schedule(p, 1.0, 1.0, 1.0, rng)
    sampled, _ = sample_points(p, moving_at, 5.0, rng)
    if gap_at is not None:
        # Drop 4 minutes of points around the middle of the core: the clock
        # time of the sampled point nearest to it, plus and minus 2 minutes.
        lat_m, lon_m = float(p.lat[gap_at]), float(p.lon[gap_at])
        nearest = min(sampled, key=lambda q: (q[0] - lat_m) ** 2 + (q[1] - lon_m) ** 2)
        sampled = [q for q in sampled if abs(q[3] - nearest[3]) > 120]
    la, lo, el, t = (np.array(c) for c in zip(*sampled, strict=True))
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
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--places", type=int, default=20)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--shares", default="0.6,0.7,0.8,0.9")
    args = parser.parse_args(argv)

    rng = np.random.default_rng(args.seed)
    params = AnalysisParams()
    step = params.distance_min_step_m
    walks: list[tuple[int, str, Track, Analysis]] = []
    lines: list[Track] = []
    skipped: dict[str, list[float]] = defaultdict(list)  # kind -> per place
    for place in range(args.places):
        core, ele, b1, b2 = core_line(rng)
        for kind in ("corner", "cut-middle"):
            skipped[kind].append(
                skipped_share(core, *cut_ends(kind, len(core), b1, b2))
            )
        origin = (place * 20_000.0, 0.0)  # places far apart
        for kind in KINDS:
            points, middle = walk(kind, core, ele, (b1, b2))
            track = to_track(points, origin, rng, middle if kind == "gap" else None)
            analysis = analyse(track, params)
            walks.append((place, kind, track, analysis))
            if kind == "as-saved":
                core_m = (len(core) - 1) * STEP_M
                lines.append(
                    stretch_line(track, analysis, APPROACH_M, APPROACH_M + core_m)
                )
    print(
        f"{args.places} invented places, {len(walks)} walks, "
        f"{sum(EXPECTED.values()) * args.places} expected passes (seed {args.seed})"
    )

    for share in (float(s) for s in args.shares.split(",")):
        p = PassParams(min_share=share)
        found: Counter[str] = Counter()
        hit = extra = missed = 0
        ratios: list[float] = []
        corner: list[tuple[float, bool]] = []  # skipped share, passed
        for place, kind, track, _ in walks:
            passes = passes_over(lines[place], track, step, p)
            if kind == "corner":
                corner.append((skipped["corner"][place], bool(passes)))
                continue
            expected = EXPECTED[kind]
            found[kind] += len(passes)
            hit += min(len(passes), expected)
            extra += max(len(passes) - expected, 0)
            missed += max(expected - len(passes), 0)
            ratios += [
                (q.to_m - q.from_m) / line_length_m(lines[place], step) for q in passes
            ]
        precision = hit / (hit + extra) if hit + extra else float("nan")
        recall = hit / (hit + missed) if hit + missed else float("nan")
        r = np.array(ratios)
        print(
            f"\nmin_share {share:.2f}: precision {precision:.3f}, recall "
            f"{recall:.3f} ({hit} found, {extra} false, {missed} missed); piece "
            f"length / line {np.median(r):.3f} ({r.min():.3f}-{r.max():.3f})"
        )
        print(
            "  passes per kind (expected per place): "
            + ", ".join(f"{k} {found[k]}/{EXPECTED[k] * args.places}" for k in EXPECTED)
        )
        passed = [c for c, ok in corner if ok]
        refused = [c for c, ok in corner if not ok]
        print(
            f"  corner cuts: {len(passed)} of {len(corner)} passed"
            + (f", skipping up to {max(passed):.1%}" if passed else "")
            + (f"; refused from {min(refused):.1%}" if refused else "")
        )

    print(
        "\ncorner cuts skip "
        f"{min(skipped['corner']):.1%}-{max(skipped['corner']):.1%} of the stretch, "
        f"cut-middle {min(skipped['cut-middle']):.0%}-"
        f"{max(skipped['cut-middle']):.0%}; detours add 60 % there and back"
    )

    # The noise floor at the default threshold. Each pass's speed factor
    # against DIN 33466 for its own distance, ascent, and descent (a walk
    # that joins at the junction does not walk the source's approach inside
    # the widened line), as a ratio to the median of the place's passes.
    p = PassParams()
    factors: dict[int, list[float]] = defaultdict(list)
    moving: dict[tuple[int, str], list[float]] = defaultdict(list)
    gap_factor: dict[int, float] = {}
    for place, kind, track, analysis in walks:
        for q in passes_over(lines[place], track, step, p):
            measured = stretch(track, analysis, q.from_m, q.to_m)
            if not measured.moving_s or measured.ascent_m is None:
                continue
            reference = din33466_breakdown(
                ScenarioInputs(
                    measured.distance_m, measured.ascent_m, measured.descent_m or 0.0
                ),
                DIN_33466_STANDARD,
            ).moving_s
            factor = reference / measured.moving_s
            moving[(place, kind)].append(measured.moving_s)
            if kind == "gap":
                gap_factor[place] = factor
            elif kind in ("as-saved", *TIMED):
                factors[place].append(factor)
    ratio = np.array(
        [f / np.median(fs) for fs in factors.values() for f in fs if len(fs) >= 3]
    )
    q10, q50, q90 = np.quantile(ratio, [0.1, 0.5, 0.9])
    print(
        f"\nDIN factor over the stretch / the place's median ({ratio.size} passes, "
        f"5 per place): median {q50:.3f}, 10-90 % {q10:.3f}-{q90:.3f}"
    )
    raw = np.array(
        [
            m / moving[(place, "as-saved")][0]
            for place in range(args.places)
            for kind in TIMED
            for m in moving.get((place, kind), [])
            if moving.get((place, "as-saved"))
        ]
    )
    print(
        f"  moving time, other walks / source walk: median {np.median(raw):.3f} "
        f"(shorter: they join at the junction)"
    )
    gap = np.array(
        [gap_factor[k] / np.median(factors[k]) for k in gap_factor if factors[k]]
    )
    if gap.size:
        print(
            f"  with a 4-minute recording gap inside: DIN factor / median "
            f"{np.median(gap):.3f} (the gap's time is not counted)"
        )

    started = time.perf_counter()
    for line in lines:
        for _, _, track, _ in walks:
            passes_over(line, track, step, p)
    seconds = time.perf_counter() - started
    print(
        f"\nsearch: {len(lines)} stretches over {len(walks)} walks in "
        f"{seconds:.1f} s ({seconds / len(lines):.2f} s per stretch)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
