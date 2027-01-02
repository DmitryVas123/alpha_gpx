"""Where the time of an activity went (Phase 15.2, ADR-033): pace by
gradient band and along the way. Descriptive only, never a fatigue estimate.

-   **Moving time per profile bin.** A "moving clock" (seconds of moving steps
    so far, ADR-007) is interpolated along the same distance axis as the
    profile bins, per source segment, exactly as ``build_profile`` does with
    the timestamps. So each bin's time splits into moving and not moving
    (stops and recording gaps), and the bins' moving time adds up to the
    activity's (up to points at the very end of a source segment that add no
    distance).
-   **Bands:** distance, moving time, horizontal speed, and vertical rate per
    gradient band of the profile (``GRADIENT_BANDS``, ADR-009). Bins without
    a gradient are in ``unknown``.
-   **Parts:** the activity cut into ``parts`` equal stretches of distance
    (bins by their midpoint). Each part has its own DIN 33466 moving time at
    the standard speeds, for its own distance, ascent, and descent; the
    part's speed factor is that time over its recorded moving time, like the
    activity's speed factor (ADR-026). Ascent and descent per part come from
    the bins, scaled to the activity's totals as in the timeline (Phase 14.1).
-   **Last part against the first:** the ratio of their speed factors. Below
    1 the last part was slower than the first *for its terrain*. It does not
    say why: fatigue, a different path surface, the weather, or a stop that
    the moving threshold missed all look the same.
-   **Pace along the way** (Phase 24.1, ADR-054): for each profile bin, the
    speed factor over a window of ``window_m`` centred on it (the DIN 33466
    standard time of the window's bins, each bin on its own terrain, over
    their recorded moving time), and its ratio to the walk's factor (the
    same over every bin). One bin is about a minute of walking and too
    noisy alone; the window and the range that noise alone gives were
    measured on generated walks (``scripts/eval_pace_along.py``).
"""

from dataclasses import dataclass

import numpy as np

from alpha.domain.analysis import Analysis
from alpha.domain.profile import (
    GRADIENT_BANDS,
    UNKNOWN_BAND,
    ProfileBin,
    cumulative_distance_m,
    gradient_band,
)
from alpha.domain.scenarios import (
    DIN_33466_STANDARD,
    ScenarioInputs,
    din33466_breakdown,
)
from alpha.domain.timing import step_states
from alpha.domain.track import FloatArray, Track

# Where last against first lands by chance alone, for the default 3 parts:
# 10-90 % of generated hikes without any slowdown (ADR-033; synthetic only).
LAST_TO_FIRST_CHANCE = (0.82, 1.07)

# Pace along the way (ADR-054): the window, and where a steady walk's
# ratios lie (5-95 % of 30 generated walks at one pace on each of five
# seeds; synthetic only). The range belongs to this window.
PACE_WINDOW_M = 250.0
PACE_ALONG_CHANCE = (0.94, 1.05)


@dataclass(frozen=True)
class PacingParams:
    """Not part of AnalysisParams: pacing reads an analysis, it does not
    change it."""

    parts: int = 3  # equal stretches of distance
    window_m: float = PACE_WINDOW_M  # pace along the way: centred window (ADR-054)

    def __post_init__(self) -> None:
        if not 2 <= self.parts <= 10:
            raise ValueError("parts must be between 2 and 10")
        if not 100.0 <= self.window_m <= 5000.0:
            raise ValueError("window_m must be between 100 and 5000")


@dataclass(frozen=True)
class BandPace:
    band: str  # a GRADIENT_BANDS label or "unknown"
    distance_m: float
    climb_m: float | None  # sum of |elevation change| of its bins
    moving_s: float
    not_moving_s: float  # stops and recording gaps

    @property
    def speed_m_s(self) -> float | None:
        """Horizontal speed while moving."""
        return self.distance_m / self.moving_s if self.moving_s > 0 else None

    @property
    def vertical_m_h(self) -> float | None:
        """Ascent (or descent) per hour while moving."""
        if self.climb_m is None or self.moving_s <= 0:
            return None
        return self.climb_m / self.moving_s * 3600


@dataclass(frozen=True)
class PartPace:
    index: int  # 0-based
    start_distance_m: float
    end_distance_m: float
    ascent_m: float | None  # scaled to the activity's ascent
    descent_m: float | None
    moving_s: float
    not_moving_s: float
    din_moving_s: float | None  # DIN 33466 standard for this part's terrain

    @property
    def distance_m(self) -> float:
        return self.end_distance_m - self.start_distance_m

    @property
    def speed_factor(self) -> float | None:
        """Observed: DIN 33466 standard moving time / recorded moving time."""
        if self.din_moving_s is None or self.moving_s <= 0:
            return None
        return self.din_moving_s / self.moving_s


@dataclass(frozen=True)
class PaceAlong:
    """Pace along the way (ADR-054), one value per profile bin.

    ``factors[i]`` is the speed factor (DIN 33466 standard time / recorded
    moving time) of the bins whose midpoints lie within ``window_m / 2`` of
    bin ``i``'s; None where they have no moving time. ``walk_factor`` is the
    same over every bin. Observed values: they say where the walk was faster
    or slower for its terrain, not why.
    """

    window_m: float
    start_distance_m: tuple[float, ...]
    end_distance_m: tuple[float, ...]
    factors: tuple[float | None, ...]
    walk_factor: float

    @property
    def ratios(self) -> tuple[float | None, ...]:
        """Each factor / the walk's: above 1 faster than the walk's own
        average pace for the terrain, below 1 slower."""
        return tuple(None if f is None else f / self.walk_factor for f in self.factors)

    @property
    def paces(self) -> tuple[str | None, ...]:
        """Per bin "slower", "usual" (within ``PACE_ALONG_CHANCE``), or
        "faster"; all None for a window the range was not measured for."""
        if self.window_m != PACE_WINDOW_M:
            return tuple(None for _ in self.factors)
        low, high = PACE_ALONG_CHANCE
        return tuple(
            None
            if r is None
            else "slower"
            if r < low
            else "faster"
            if r > high
            else "usual"
            for r in self.ratios
        )

    def runs(self) -> tuple[tuple[str, float, float], ...]:
        """The stretches of neighbouring bins with the same pace other than
        "usual": (pace, start_distance_m, end_distance_m), in walking order;
        empty for a window the range was not measured for."""
        out: list[tuple[str, float, float]] = []
        for pace, start, end in zip(
            self.paces, self.start_distance_m, self.end_distance_m, strict=True
        ):
            if pace is None or pace == "usual":
                continue
            if out and out[-1][0] == pace and out[-1][2] == start:
                out[-1] = (pace, out[-1][1], end)
            else:
                out.append((pace, start, end))
        return tuple(out)

    def distance_m(self, pace: str) -> float:
        """The distance of the bins with this pace."""
        return sum(e - s for p, s, e in self.runs() if p == pace)


@dataclass(frozen=True)
class Pacing:
    bands: tuple[BandPace, ...]  # in band order, unknown last; empty bands kept
    parts: tuple[PartPace, ...]
    moving_s: float  # sum over the bins
    params: PacingParams
    along: PaceAlong | None = None  # None without complete elevation

    @property
    def last_to_first(self) -> float | None:
        """Speed factor of the last part / of the first; None if either is
        unknown, or fewer than two parts (fewer profile bins than parts)."""
        if len(self.parts) < 2:
            return None
        first, last = self.parts[0].speed_factor, self.parts[-1].speed_factor
        if first is None or last is None:
            return None
        return last / first

    @property
    def last_to_first_beyond_chance(self) -> bool | None:
        """Outside ``LAST_TO_FIRST_CHANCE``; None when the ratio is unknown or
        the range was not measured for this number of parts."""
        ratio = self.last_to_first
        if ratio is None or self.params.parts != 3:
            return None
        low, high = LAST_TO_FIRST_CHANCE
        return not low <= ratio <= high


def pace_along(
    track: Track, analysis: Analysis, params: PacingParams | None = None
) -> PaceAlong | None:
    """Pace along the way; None for a track without moving time (a planned
    route), without profile bins, or without complete elevation."""
    pp = params or PacingParams()
    moving = moving_s_per_bin(track, analysis.profile, analysis)
    return None if moving is None else _pace_along(analysis, moving, pp)


def _pace_along(
    analysis: Analysis, moving: FloatArray, pp: PacingParams
) -> PaceAlong | None:
    bins = analysis.profile
    if not bins or any(b.ele_change_m is None for b in bins):
        return None
    change = np.array([b.ele_change_m for b in bins], dtype=np.float64)
    up_down = scaled_up_down(change, analysis)
    if up_down is None or not moving.sum() > 0:
        return None
    ups, downs = up_down
    starts = np.array([b.start_distance_m for b in bins])
    ends = np.array([b.end_distance_m for b in bins])
    din = np.array(
        [
            din33466_breakdown(
                ScenarioInputs(float(e - s), float(u), float(d)), DIN_33466_STANDARD
            ).moving_s
            for s, e, u, d in zip(starts, ends, ups, downs, strict=True)
        ]
    )
    mids = (starts + ends) / 2
    factors: list[float | None] = []
    for mid in mids:
        near = np.abs(mids - mid) <= pp.window_m / 2
        seconds = float(moving[near].sum())
        factors.append(float(din[near].sum()) / seconds if seconds > 0 else None)
    return PaceAlong(
        pp.window_m,
        tuple(float(v) for v in starts),
        tuple(float(v) for v in ends),
        tuple(factors),
        float(din.sum() / moving.sum()),
    )


# Time against distance (Phase 24.2): a walk's moving time from the start of a
# stretch, every 50 m of it (the profile's bin length).
ALONG_STEP_M = 50.0


def along_positions(length_m: float, step_m: float = ALONG_STEP_M) -> tuple[float, ...]:
    """0, step, 2 step, ... and ``length_m`` itself (the last step shorter)."""
    if not length_m > 0 or not step_m > 0:
        raise ValueError("length and step must be > 0")
    n = int(np.floor(length_m / step_m + 1e-9))
    out = [k * step_m for k in range(n + 1)]
    if length_m - out[-1] > 1e-6:
        out.append(length_m)
    return tuple(out)


def moving_along(
    track: Track,
    analysis: Analysis,
    from_m: float,
    to_m: float,
    length_m: float,
    step_m: float = ALONG_STEP_M,
) -> tuple[float, ...] | None:
    """Recorded moving seconds from ``from_m`` on the walk's profile, at
    ``along_positions(length_m, step_m)`` of a stretch ``length_m`` long:
    the walk's own ``from_m`` to ``to_m`` scaled to that length, so walks
    measured over slightly different ranges line up. Moving time is
    interpolated linearly within a bin. None without moving time or
    profile bins."""
    if not to_m > from_m:
        raise ValueError("to must be after from")
    bins = analysis.profile
    moving = moving_s_per_bin(track, bins, analysis) if bins else None
    if moving is None:
        return None
    # Each bin's start and end with the clock before and after it, so a
    # bin edge that is not the next bin's start (between source segments)
    # still interpolates within its own bin.
    edges = np.ravel([(b.start_distance_m, b.end_distance_m) for b in bins])
    after = np.cumsum(moving)
    clock = np.ravel(np.column_stack([after - moving, after]))
    at = from_m + np.array(along_positions(length_m, step_m)) / length_m * (
        to_m - from_m
    )
    seconds = np.interp(at, edges, clock) - np.interp(from_m, edges, clock)
    return tuple(float(v) for v in seconds)


def moving_s_per_bin(
    track: Track, bins: tuple[ProfileBin, ...], analysis: Analysis
) -> FloatArray | None:
    """Moving seconds in each profile bin; None without usable timestamps."""
    p = analysis.params
    states = step_states(
        track, p.quality.gap_threshold_s, p.moving_window_s, p.moving_min_speed_m_s
    )
    if states is None or not bins:
        return None
    moving, _ = states
    clock = np.concatenate(([0.0], np.cumsum(np.diff(track.time_utc_s) * moving)))
    distance = cumulative_distance_m(track, p.distance_min_step_m)
    starts = np.array([b.start_distance_m for b in bins])
    ends = np.array([b.end_distance_m for b in bins])
    out = np.zeros(len(bins))
    for segment in np.unique(track.source_segment):
        idx = np.flatnonzero(track.source_segment == segment)
        axis, first = np.unique(distance[idx], return_index=True)
        if len(axis) < 2:
            continue
        lo = np.maximum(starts, axis[0])
        hi = np.minimum(ends, axis[-1])
        inside = hi > lo
        c = clock[idx][first]
        out[inside] += np.interp(hi[inside], axis, c) - np.interp(lo[inside], axis, c)
    return out


def pacing(
    track: Track, analysis: Analysis, params: PacingParams | None = None
) -> Pacing | None:
    """Pace by gradient band and by part; None for a track without time (a
    planned route) or without profile bins."""
    pp = params or PacingParams()
    bins = analysis.profile
    moving = moving_s_per_bin(track, bins, analysis)
    if moving is None or any(b.elapsed_s is None for b in bins):
        return None
    elapsed = np.array([b.elapsed_s for b in bins], dtype=np.float64)
    # Interpolation can leave a hair of float error; never below zero.
    not_moving = np.maximum(elapsed - moving, 0.0)
    with_ele = all(b.ele_change_m is not None for b in bins)
    change = np.array(
        [b.ele_change_m if b.ele_change_m is not None else np.nan for b in bins]
    )
    return Pacing(
        _bands(bins, moving, not_moving, change),
        _parts(bins, moving, not_moving, change if with_ele else None, analysis, pp),
        float(moving.sum()),
        pp,
        _pace_along(analysis, moving, pp),
    )


def _bands(
    bins: tuple[ProfileBin, ...],
    moving: FloatArray,
    not_moving: FloatArray,
    change: FloatArray,
) -> tuple[BandPace, ...]:
    labels = [label for label, _, _ in GRADIENT_BANDS] + [UNKNOWN_BAND]
    of_bin = np.array([gradient_band(b.gradient_percent) for b in bins])
    length = np.array([b.length_m for b in bins])
    out = []
    for label in labels:
        k = of_bin == label
        climbs = np.abs(change[k])
        out.append(
            BandPace(
                label,
                float(length[k].sum()),
                None if np.isnan(climbs).any() else float(climbs.sum()),
                float(moving[k].sum()),
                float(not_moving[k].sum()),
            )
        )
    return tuple(out)


def equal_parts(bins: tuple[ProfileBin, ...], parts: int) -> np.ndarray:
    """Index of the equal stretch of distance each bin is in, by its midpoint."""
    starts = np.array([b.start_distance_m for b in bins])
    ends = np.array([b.end_distance_m for b in bins])
    at = (starts + ends) / 2 / float(ends[-1]) * parts
    return np.asarray(np.minimum(at, parts - 1), dtype=np.int64)


def scaled_up_down(
    change: FloatArray | None, analysis: Analysis
) -> tuple[FloatArray, FloatArray] | None:
    """Ascent and descent per bin, scaled so they add up to the activity's
    ascent and descent (as the timeline, Phase 14.1); None without them."""
    s = analysis.summary
    if change is None or s.ascent_m is None or s.descent_m is None:
        return None
    up, down = np.maximum(change, 0.0), np.maximum(-change, 0.0)
    total_up, total_down = float(up.sum()), float(down.sum())
    return (
        up * (s.ascent_m / total_up if total_up > 0 else 0.0),
        down * (s.descent_m / total_down if total_down > 0 else 0.0),
    )


def _parts(
    bins: tuple[ProfileBin, ...],
    moving: FloatArray,
    not_moving: FloatArray,
    change: FloatArray | None,
    analysis: Analysis,
    pp: PacingParams,
) -> tuple[PartPace, ...]:
    starts = np.array([b.start_distance_m for b in bins])
    ends = np.array([b.end_distance_m for b in bins])
    part_of = equal_parts(bins, pp.parts)
    up_down = scaled_up_down(change, analysis)

    out = []
    for k in range(pp.parts):
        m = part_of == k
        if not m.any():  # fewer bins than parts: a very short activity
            continue
        ascent = descent = din = None
        if up_down is not None:
            ascent = float(up_down[0][m].sum())
            descent = float(up_down[1][m].sum())
            distance = float((ends[m] - starts[m]).sum())
            din = din33466_breakdown(
                ScenarioInputs(distance, ascent, descent), DIN_33466_STANDARD
            ).moving_s
        out.append(
            PartPace(
                k,
                float(starts[m].min()),
                float(ends[m].max()),
                ascent,
                descent,
                float(moving[m].sum()),
                float(not_moving[m].sum()),
                din,
            )
        )
    return tuple(out)
