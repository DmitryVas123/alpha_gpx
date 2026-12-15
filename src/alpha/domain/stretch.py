"""A stretch of a track chosen on its profile (Phase 20.2, ADR-048).

The stretch is widened to whole profile bins, the bins the page draws, so
it covers every bin the request touches. Its numbers keep the definitions
of the whole track:

-   distance, start and end elevation, net change, and average gradient
    from the bins (the gradient of the profile, ADR-009);
-   ascent, descent, lowest and highest point from the points inside, with
    the hysteresis of the summary (ADR-004), per source segment; a cut
    inside a source segment adds the elevation interpolated at the cut.
    Over the whole track they equal the summary's values;
-   elapsed and moving time from the bins (ADR-007, as pacing, ADR-033);
    unknown for a planned route;
-   the analysis warnings that point at points or bins inside the stretch.

Descriptive only, nothing is estimated.
"""

from dataclasses import dataclass

import numpy as np

from alpha.domain.analysis import Analysis
from alpha.domain.elevation import hysteresis_ascent_descent
from alpha.domain.pacing import moving_s_per_bin
from alpha.domain.profile import ProfileBin, cumulative_distance_m
from alpha.domain.quality import WarningCode
from alpha.domain.text import msg
from alpha.domain.track import Track

# Float slack for an end given as the track's own distance.
_END_SLACK_M = 1e-6


@dataclass(frozen=True)
class StretchWarning:
    code: WarningCode
    count: int  # flagged points (or steps) or bins inside the stretch


@dataclass(frozen=True)
class Stretch:
    requested_from_m: float
    requested_to_m: float
    start_distance_m: float  # widened to bin edges
    end_distance_m: float
    first_bin: int
    last_bin: int
    ele_start_m: float | None
    ele_end_m: float | None
    net_change_m: float | None  # sum of the bins' changes
    ascent_m: float | None
    descent_m: float | None
    min_elevation_m: float | None
    max_elevation_m: float | None
    steepest_up_percent: float | None  # steepest bin up; None if none rises
    steepest_down_percent: float | None  # steepest bin down (negative)
    elapsed_s: float | None  # time in the bins, recording gaps excluded
    moving_s: float | None
    warnings: tuple[StretchWarning, ...]

    @property
    def distance_m(self) -> float:
        return self.end_distance_m - self.start_distance_m

    @property
    def average_gradient_percent(self) -> float | None:
        if self.net_change_m is None or self.distance_m <= 0:
            return None
        return self.net_change_m / self.distance_m * 100

    @property
    def not_moving_s(self) -> float | None:
        if self.elapsed_s is None or self.moving_s is None:
            return None
        return max(self.elapsed_s - self.moving_s, 0.0)

    @property
    def speed_m_s(self) -> float | None:
        """Horizontal speed while moving."""
        if self.moving_s is None or self.moving_s <= 0:
            return None
        return self.distance_m / self.moving_s

    @property
    def ascent_m_h(self) -> float | None:
        """Ascent per moving hour."""
        return _per_hour(self.ascent_m, self.moving_s)

    @property
    def descent_m_h(self) -> float | None:
        """Descent per moving hour."""
        return _per_hour(self.descent_m, self.moving_s)


def _per_hour(metres: float | None, seconds: float | None) -> float | None:
    if metres is None or seconds is None or seconds <= 0:
        return None
    return metres / seconds * 3600


def stretch(track: Track, analysis: Analysis, from_m: float, to_m: float) -> Stretch:
    """The stretch from ``from_m`` to ``to_m`` (metres along the profile),
    widened to whole profile bins. ``ValueError`` for an empty or reversed
    range, a range outside the track, or a track without profile bins."""
    bins = analysis.profile
    if not bins:
        raise ValueError(msg("the track has no profile, so no stretch"))
    total = bins[-1].end_distance_m
    if not (np.isfinite(from_m) and np.isfinite(to_m)):
        raise ValueError(msg("from and to must be numbers"))
    if not 0 <= from_m < to_m <= total + _END_SLACK_M:
        raise ValueError(
            msg(
                "a stretch needs 0 <= from < to <= {total_km} km",
                total_km=f"{total / 1000:.3f}",
            )
        )
    chosen = tuple(
        b for b in bins if b.end_distance_m > from_m and b.start_distance_m < to_m
    )
    start, end = chosen[0].start_distance_m, chosen[-1].end_distance_m
    distance = cumulative_distance_m(track, analysis.params.distance_min_step_m)

    elevation = _elevation(track, distance, start, end, analysis)
    with_ele = all(b.ele_change_m is not None for b in chosen)
    grades = [b.gradient_percent for b in chosen if b.gradient_percent is not None]
    ups = [g for g in grades if g > 0]
    downs = [g for g in grades if g < 0]

    elapsed = moving = None
    if all(b.elapsed_s is not None for b in chosen):
        per_bin = moving_s_per_bin(track, chosen, analysis)
        if per_bin is not None:
            elapsed = float(sum(b.elapsed_s or 0.0 for b in chosen))
            moving = float(per_bin.sum())

    return Stretch(
        requested_from_m=float(from_m),
        requested_to_m=float(to_m),
        start_distance_m=start,
        end_distance_m=end,
        first_bin=chosen[0].index,
        last_bin=chosen[-1].index,
        ele_start_m=chosen[0].ele_start_m,
        ele_end_m=chosen[-1].ele_end_m,
        net_change_m=float(sum(b.ele_change_m or 0.0 for b in chosen))
        if with_ele
        else None,
        ascent_m=None if elevation is None else elevation[0],
        descent_m=None if elevation is None else elevation[1],
        min_elevation_m=None if elevation is None else elevation[2],
        max_elevation_m=None if elevation is None else elevation[3],
        steepest_up_percent=max(ups) if ups else None,
        steepest_down_percent=min(downs) if downs else None,
        elapsed_s=elapsed,
        moving_s=moving,
        warnings=_warnings(analysis, distance, start, end, chosen),
    )


def _elevation(
    track: Track,
    distance: np.ndarray,
    start: float,
    end: float,
    analysis: Analysis,
) -> tuple[float, float, float, float] | None:
    """(ascent, descent, min, max) of the points in [start, end], per source
    segment; None unless every point has elevation (as the summary)."""
    if not track.has_elevation:
        return None
    threshold = analysis.params.ascent_threshold_m
    ascent = descent = 0.0
    lows: list[float] = []
    highs: list[float] = []
    for segment in np.unique(track.source_segment):
        idx = np.flatnonzero(track.source_segment == segment)
        d, ele = distance[idx], track.ele_raw_m[idx]
        lo, hi = max(start, float(d[0])), min(end, float(d[-1]))
        if hi <= lo:  # the segment only touches the stretch, or has no length
            continue
        # The interpolation axis keeps the first point at each distance.
        axis, first = np.unique(d, return_index=True)
        inside = ele[(d >= lo) & (d <= hi)]
        parts = []
        if lo > axis[0]:
            parts.append([float(np.interp(lo, axis, ele[first]))])
        parts.append(inside.tolist())
        if hi < axis[-1]:
            parts.append([float(np.interp(hi, axis, ele[first]))])
        series = np.array([v for p in parts for v in p], dtype=np.float64)
        up, down = hysteresis_ascent_descent(series, threshold)
        ascent += up
        descent += down
        lows.append(float(series.min()))
        highs.append(float(series.max()))
    if not lows:
        return None
    return ascent, descent, min(lows), max(highs)


def _warnings(
    analysis: Analysis,
    distance: np.ndarray,
    start: float,
    end: float,
    chosen: tuple[ProfileBin, ...],
) -> tuple[StretchWarning, ...]:
    indices = {b.index for b in chosen}
    out = []
    for w in analysis.warnings:
        if w.bin_indices:
            count = sum(1 for i in w.bin_indices if i in indices)
        elif w.point_indices:
            count = sum(1 for i in w.point_indices if start <= distance[i] <= end)
        else:
            continue
        if count:
            out.append(StretchWarning(w.code, count))
    return tuple(out)
