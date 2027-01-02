"""The duration methods along one hike (Phase 24.3, ADR-054).

Each registered method's moving time from the start to every 50 m profile
bin's end, by the timeline's rule (the method applied to the way up to the
point), with the published speeds of each method and DIN 33466's standard
speeds. For an activity, the recorded moving time at the same points. Per
kilometre, how far the methods are apart: the slowest method's time for
that kilometre over the fastest's.

All method times are estimates; the recorded time is an observation. The
module says where the methods' rules give different times, never which one
is right.
"""

from dataclasses import dataclass

import numpy as np

from alpha.domain.analysis import Analysis
from alpha.domain.pacing import moving_s_per_bin
from alpha.domain.scenarios import (
    SCENARIO_METHODS,
    ScenarioInputError,
    bins_inputs,
    din_assumptions,
    moving_at_bin_ends,
)
from alpha.domain.track import Track

REFERENCE_METHOD = "din33466"
SPREAD_KM_M = 1000.0
# Slowest over fastest method time in a kilometre: below 1.5 "close", from
# 1.5 to 2 "apart", from 2 "far". On flat ground the methods' published
# speeds (4 to 5 km/h) alone give about 1.26.
SPREAD_CLASSES = (1.5, 2.0)


@dataclass(frozen=True)
class MethodAlong:
    """One method's moving time from the start at every point (s), and
    where it reaches each full hour (m)."""

    method: str
    moving_s: tuple[float, ...]
    hour_marks_m: tuple[float, ...] = ()


@dataclass(frozen=True)
class KilometreSpread:
    """How far the methods are apart in one kilometre of the way."""

    start_distance_m: float
    end_distance_m: float
    ratio: float | None  # slowest / fastest method time; None if any is 0
    spread: str | None  # "close" | "apart" | "far"
    fastest: str
    slowest: str


@dataclass(frozen=True)
class MethodsAlong:
    """Every method along one hike (positions on the profile, m)."""

    distances_m: tuple[float, ...]  # 0 and every profile bin's end
    methods: tuple[MethodAlong, ...]  # registry order, the ones that apply
    left_out: tuple[tuple[str, str], ...]  # (method, reason)
    recorded: MethodAlong | None  # an activity's moving time ("recorded")
    kilometres: tuple[KilometreSpread, ...]

    def method(self, name: str) -> MethodAlong | None:
        return next((m for m in self.methods if m.method == name), None)

    def spread_runs(self) -> tuple[tuple[str, float, float], ...]:
        """(spread, start m, end m) for each run of kilometres in one class."""
        runs: list[tuple[str, float, float]] = []
        for k in self.kilometres:
            if k.spread is None:
                continue
            if runs and runs[-1][0] == k.spread and runs[-1][2] == k.start_distance_m:
                runs[-1] = (k.spread, runs[-1][1], k.end_distance_m)
            else:
                runs.append((k.spread, k.start_distance_m, k.end_distance_m))
        return tuple(runs)


def spread_class(ratio: float | None) -> str | None:
    if ratio is None:
        return None
    close, far = SPREAD_CLASSES
    return "close" if ratio < close else "apart" if ratio < far else "far"


def hour_marks(
    distances_m: tuple[float, ...], moving_s: tuple[float, ...]
) -> tuple[float, ...]:
    """Where the moving time reaches each full hour (m), linear within a bin;
    a bin without moving time (a stop) keeps the first point it is reached."""
    if not moving_s:
        return ()
    total = moving_s[-1]
    marks = []
    for hour in range(1, int(total // 3600) + 1):
        target = hour * 3600.0
        i = next(i for i, v in enumerate(moving_s) if v >= target)
        before, after = moving_s[i - 1], moving_s[i]
        f = (target - before) / (after - before) if after > before else 1.0
        marks.append(distances_m[i - 1] + f * (distances_m[i] - distances_m[i - 1]))
    return tuple(marks)


def methods_along(
    analysis: Analysis, track: Track | None = None
) -> MethodsAlong | None:
    """Every method's moving time along the hike, and per kilometre how far
    they are apart. ``track`` with timestamps adds the recorded moving time.
    None without complete elevation (every method needs ascent and descent).
    A method that refuses the profile (Tobler on bins steeper than 100 %) is
    left out with its reason."""
    bins = analysis.profile
    if not bins:
        return None
    standard = din_assumptions()
    methods: list[MethodAlong] = []
    left_out: list[tuple[str, str]] = []
    for name, spec in SCENARIO_METHODS.items():
        try:
            moving = moving_at_bin_ends(analysis, standard, 1.0, spec.breakdown)
        except ScenarioInputError as exc:
            left_out.append((name, str(exc)))
            continue
        if moving is None:
            return None  # incomplete elevation: no method applies
        methods.append(MethodAlong(name, moving))
    if not methods:
        return None
    distances = (bins[0].start_distance_m, *(b.end_distance_m for b in bins))
    recorded = None
    if track is not None:
        per_bin = moving_s_per_bin(track, bins, analysis)
        if per_bin is not None:
            clock = (0.0, *(float(v) for v in np.cumsum(per_bin)))
            recorded = MethodAlong("recorded", clock, hour_marks(distances, clock))
    return MethodsAlong(
        distances_m=distances,
        methods=tuple(
            MethodAlong(m.method, m.moving_s, hour_marks(distances, m.moving_s))
            for m in methods
        ),
        left_out=tuple(left_out),
        recorded=recorded,
        kilometres=_kilometres(analysis, methods),
    )


def _kilometres(
    analysis: Analysis, methods: list[MethodAlong]
) -> tuple[KilometreSpread, ...]:
    """Bins by the kilometre their midpoint lies in (a last piece shorter
    than half a kilometre joins the one before). Each method is applied to
    the kilometre on its own: DIN 33466's max(h, v) + min(h, v) / 2 of the
    kilometre, not the difference of its times from the start, which after
    a climb grows by only half the flat time."""
    bins = analysis.profile
    groups: dict[int, list[int]] = {}
    for i, b in enumerate(bins):
        mid = (b.start_distance_m + b.end_distance_m) / 2
        groups.setdefault(int(mid // SPREAD_KM_M), []).append(i)
    parts = [idx for _, idx in sorted(groups.items())]
    if len(parts) > 1:
        last = parts[-1]
        length = bins[last[-1]].end_distance_m - bins[last[0]].start_distance_m
        if length < SPREAD_KM_M / 2:
            parts[-2:] = [parts[-2] + last]
    standard = din_assumptions()
    out = []
    for idx in parts:
        inputs = bins_inputs(analysis, idx[0], idx[-1] + 1)
        if inputs is None:
            return ()
        times = {
            m.method: SCENARIO_METHODS[m.method]
            .breakdown(inputs, standard, 1.0)
            .moving_s
            for m in methods
        }
        fastest = min(times, key=lambda k: times[k])
        slowest = max(times, key=lambda k: times[k])
        ratio = times[slowest] / times[fastest] if times[fastest] > 0 else None
        out.append(
            KilometreSpread(
                start_distance_m=bins[idx[0]].start_distance_m,
                end_distance_m=bins[idx[-1]].end_distance_m,
                ratio=ratio,
                spread=spread_class(ratio),
                fastest=fastest,
                slowest=slowest,
            )
        )
    return tuple(out)
