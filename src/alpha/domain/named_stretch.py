"""Walks over a named stretch (Phase 23.1, ADR-053).

A named stretch is a line of its own: the points of a stretch of a track
(20.2, ADR-048), widened to whole profile bins, saved under a name. A walk
passes over it when, in this order,

1.  it passes the line's start within ``end_distance_m``;
2.  it then passes the line's end within ``end_distance_m``, after covering
    at least ``min_along_share`` of the line's length (so the end of a
    stretch that ends where it starts is not "passed" at the start);
3.  the piece of the walk between the two follows the line, and the line
    the piece, by at least ``min_share`` both ways (the same-line rule of
    ADR-032), and does not go the other way along it.

The search goes on after each pass, so a walk over the stretch twice (a
lap) passes twice; a walk the other way round never passes the start before
the end and is not a pass. A walk that leaves the stretch for a detour or
cuts a corner follows less of it and is refused when that is more than the
threshold allows: its time would not be comparable.

Only point indices, distances along the walk, and shares leave this module;
the caller measures each pass as a stretch of the walk (``domain.stretch``).
"""

from dataclasses import dataclass

import numpy as np

from alpha.domain.analysis import Analysis
from alpha.domain.geodesy import EARTH_RADIUS_M
from alpha.domain.overlap import OverlapParams, first_passes, overlap, same_direction
from alpha.domain.profile import cumulative_distance_m, points_between
from alpha.domain.scenarios import (
    DIN_33466_STANDARD,
    ScenarioInputs,
    din33466_breakdown,
)
from alpha.domain.stretch import Stretch, stretch
from alpha.domain.text import msg
from alpha.domain.track import Track, take_points

# The speed factor over a pass (DIN 33466 time / moving time), divided by the
# median of all passes over the stretch, by the same hiker on generated
# walks (scripts/eval_named_stretch.py, 10-90 % over five seeds of 20
# stretches): a ratio in this range is not distinguishable from day-to-day
# pace (ADR-053). The factor, not the time, as the parts of the walks
# measured differ a little in length and climb.
NAMED_STRETCH_CHANCE = (0.92, 1.08)

# Fewer passes with a speed factor give no median to compare with.
MIN_PASSES_FOR_CHANCE = 3


@dataclass(frozen=True)
class PassParams:
    """Thresholds (ADR-053). The reach, sampling, and direction rule are
    those of same-line groups (ADR-032); the share is stricter, as the time
    over the piece is compared: at 0.8, corner cuts skipping up to 12 % of
    the stretch passed on generated walks, at 0.9 up to 3 %."""

    max_distance_m: float = 50.0
    sample_spacing_m: float = 25.0
    min_share: float = 0.9  # both ways
    direction_share: float = 0.7
    direction_min_steps: int = 4
    # The ends: the saved line is widened to whole profile bins (ADR-048), so
    # it can begin up to a bin (50 m) before the junction where another walk
    # joins it; plus the reach. As a plan's timeline point (Phase 15.10).
    end_distance_m: float = 100.0
    # Between passing the start and passing the end, at least this share of
    # the line's length.
    min_along_share: float = 0.5
    # A shorter line cannot be told apart from walking past its ends.
    min_length_m: float = 200.0

    def __post_init__(self) -> None:
        if not (
            self.max_distance_m > 0
            and self.sample_spacing_m > 0
            and self.end_distance_m > 0
        ):
            raise ValueError("distances must be > 0")
        if not 0 < self.min_share <= 1:
            raise ValueError("min_share must be in (0, 1]")
        if not 0.5 < self.direction_share <= 1:
            raise ValueError("direction_share must be in (0.5, 1]")
        if self.direction_min_steps < 1:
            raise ValueError("direction_min_steps must be >= 1")
        if not 0 <= self.min_along_share <= 1:
            raise ValueError("min_along_share must be in [0, 1]")
        if self.min_length_m < 2 * self.end_distance_m:
            raise ValueError("min_length_m must be at least twice end_distance_m")

    @property
    def overlap_params(self) -> OverlapParams:
        return OverlapParams(self.max_distance_m, self.sample_spacing_m, self.min_share)


@dataclass(frozen=True)
class StretchPass:
    first_point: int  # of the walk, nearest to the line's start
    last_point: int  # nearest to the line's end
    # Along the walk's jitter-filtered distance (as its profile): the range
    # to measure as a stretch of the walk.
    from_m: float
    to_m: float
    walk_on_line: float  # share of the piece within reach of the line
    line_on_walk: float  # share of the line within reach of the piece


def stretch_line(track: Track, analysis: Analysis, from_m: float, to_m: float) -> Track:
    """The line of the stretch ``from_m`` to ``to_m`` of ``track``, widened
    to whole profile bins as ``domain.stretch`` does: the points from the
    last one at or before the first bin's start to the first one at or after
    the last bin's end, source segments kept. ``ValueError`` as ``stretch``."""
    chosen = stretch(track, analysis, from_m, to_m)
    return points_between(
        track,
        chosen.start_distance_m,
        chosen.end_distance_m,
        analysis.params.distance_min_step_m,
    )


def line_length_m(line: Track, min_step_m: float) -> float:
    distance = cumulative_distance_m(line, min_step_m)
    return float(distance[-1]) if distance.size else 0.0


def check_length(
    line: Track, min_step_m: float, params: PassParams | None = None
) -> float:
    """The line's length; ``ValueError`` below ``params.min_length_m``."""
    p = params or PassParams()
    length = line_length_m(line, min_step_m)
    if length < p.min_length_m:
        raise ValueError(
            msg(
                "a named stretch needs at least {min_m} m",
                min_m=f"{p.min_length_m:.0f}",
            )
        )
    return length


def passes_over(
    line: Track,
    walk: Track,
    min_step_m: float,
    params: PassParams | None = None,
) -> tuple[StretchPass, ...]:
    """Every pass of ``walk`` over ``line``, in walking order.

    ``min_step_m`` is the jitter filter of the walk's analysis
    (``AnalysisParams.distance_min_step_m``), so ``from_m`` and ``to_m`` are
    distances on the walk's profile. ``ValueError`` for a line shorter than
    ``params.min_length_m``.
    """
    p = params or PassParams()
    length = check_length(line, min_step_m, p)
    if walk.point_count < 2 or not _boxes_meet(line, walk, p.end_distance_m):
        return ()
    along = cumulative_distance_m(walk, min_step_m)
    start = (float(line.lat_deg[0]), float(line.lon_deg[0]))
    end = (float(line.lat_deg[-1]), float(line.lon_deg[-1]))
    out: list[StretchPass] = []
    begin = 0
    while begin < walk.point_count - 1:
        rest = take_points(walk, begin, walk.point_count - 1)
        found = first_passes(
            rest, (start, end), p.end_distance_m, (0.0, p.min_along_share * length)
        )
        if found[0] is None or found[1] is None:
            break
        last = _nearest_while_close(
            walk, begin + found[1].index, end, p.end_distance_m, walk.point_count - 1
        )
        first = _nearest_while_close(
            walk, begin + found[0].index, start, p.end_distance_m, last
        )
        piece = take_points(walk, first, last)
        shares = overlap(piece, line, p.overlap_params)
        if (
            last > first
            and shares.score >= p.min_share
            and same_direction(
                piece,
                line,
                p.overlap_params,
                share=p.direction_share,
                min_steps=p.direction_min_steps,
            )
            is not False
        ):
            out.append(
                StretchPass(
                    first_point=first,
                    last_point=last,
                    from_m=float(along[first]),
                    to_m=float(along[last]),
                    walk_on_line=shares.a_on_b,
                    line_on_walk=shares.b_on_a,
                )
            )
            begin = last  # a lap starts again after this pass
        else:
            # Refused: try the next time the walk comes to the start. Always
            # after this candidate: a point at the edge of the reach can be
            # inside for ``first_passes`` (projected around the walk) and
            # outside here (projected around the start).
            begin = _leaves_reach(walk, first + 1, start, p.end_distance_m)
    return tuple(out)


def _nearest_while_close(
    walk: Track, index: int, place: tuple[float, float], reach: float, stop: int
) -> int:
    """The walk's point nearest ``place`` from ``index`` until the walk is
    farther than twice ``reach`` from it (at most up to ``stop``).

    ``first_passes`` takes the nearest point of the first unbroken run within
    ``reach``; GPS noise near the edge of the reach can end that run early, a
    hundred metres before the place itself.
    """
    lat0, lon0 = place
    seen = slice(index, stop + 1)
    dx = (
        EARTH_RADIUS_M
        * np.cos(np.radians(lat0))
        * np.radians(walk.lon_deg[seen] - lon0)
    )
    dy = EARTH_RADIUS_M * np.radians(walk.lat_deg[seen] - lat0)
    d = np.hypot(dx, dy)
    away = np.flatnonzero(d > 2 * reach)
    close = d[: int(away[0])] if away.size else d
    return index + int(np.argmin(close)) if close.size else index


def _leaves_reach(
    walk: Track, index: int, place: tuple[float, float], reach: float
) -> int:
    """The first point from ``index`` on farther than ``reach`` from
    ``place`` (the last point if none is)."""
    lat0, lon0 = place
    dx = (
        EARTH_RADIUS_M
        * np.cos(np.radians(lat0))
        * np.radians(walk.lon_deg[index:] - lon0)
    )
    dy = EARTH_RADIUS_M * np.radians(walk.lat_deg[index:] - lat0)
    away = np.flatnonzero(np.hypot(dx, dy) > reach)
    return index + int(away[0]) if away.size else walk.point_count - 1


def _boxes_meet(a: Track, b: Track, reach: float) -> bool:
    """Do the two bounding boxes come within ``reach`` of each other?"""
    margin = reach / 111_000.0
    lat_margin = margin
    lon_margin = margin / max(np.cos(np.radians(float(np.mean(a.lat_deg)))), 0.01)
    return not (
        a.lat_deg.max() + lat_margin < b.lat_deg.min()
        or b.lat_deg.max() + lat_margin < a.lat_deg.min()
        or a.lon_deg.max() + lon_margin < b.lon_deg.min()
        or b.lon_deg.max() + lon_margin < a.lon_deg.min()
    )


def din_moving_s(measured: Stretch) -> float | None:
    """DIN 33466 moving time (standard hiker) for the stretch as walked: its
    distance, ascent, and descent. None without elevation."""
    if measured.ascent_m is None or measured.descent_m is None:
        return None
    return din33466_breakdown(
        ScenarioInputs(measured.distance_m, measured.ascent_m, measured.descent_m),
        DIN_33466_STANDARD,
    ).moving_s


def ratios_to_median(
    factors: tuple[float | None, ...],
) -> tuple[float | None, ...]:
    """Each speed factor divided by the median of the known ones; all None
    with fewer than ``MIN_PASSES_FOR_CHANCE`` known."""
    known = [f for f in factors if f is not None]
    if len(known) < MIN_PASSES_FOR_CHANCE:
        return tuple(None for _ in factors)
    median = float(np.median(known))
    return tuple(None if f is None else f / median for f in factors)


def beyond_chance(ratio: float | None) -> bool | None:
    """Outside ``NAMED_STRETCH_CHANCE``; None without a ratio."""
    if ratio is None:
        return None
    low, high = NAMED_STRETCH_CHANCE
    return not low <= ratio <= high


def measure_pass(track: Track, analysis: Analysis, passed: StretchPass) -> Stretch:
    """The pass as a stretch of the walk (ADR-048), its ends snapped to the
    nearest profile bin edges rather than widened: the pass starts at the
    walk's point nearest the line's start, often a few metres before a bin
    edge, and widening would add a whole bin at each end."""
    bins = analysis.profile
    edges = [b.start_distance_m for b in bins] + [bins[-1].end_distance_m]
    first = min(range(len(edges)), key=lambda k: abs(edges[k] - passed.from_m))
    last = min(range(len(edges)), key=lambda k: abs(edges[k] - passed.to_m))
    last = max(last, first + 1)
    if last >= len(edges):
        first, last = len(edges) - 2, len(edges) - 1
    return stretch(track, analysis, edges[first], edges[last])
