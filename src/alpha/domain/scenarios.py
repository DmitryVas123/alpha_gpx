"""Duration scenarios from explicit assumptions (DATA_MODEL.md §7.2, ADR-005).

A scenario is an **estimate**, never an observation. Every result carries the
method, the assumptions (and where they came from), and a breakdown.

Structure: a *method* (formula, registered by name) is applied to an analysis
with *assumptions* supplied by the caller. Assumptions may be typed in, taken
from a labelled preset, or, later, fitted from personal history by code outside
the domain; the domain only records their source.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass, replace
from enum import StrEnum

from alpha.domain.analysis import Analysis, TrackSummary
from alpha.domain.heights import HeightParams, HeightProfile, height_profile
from alpha.domain.text import msg

DEFAULT_SPEED_MULTIPLIERS: tuple[float, ...] = (1.2, 1.0, 0.8)


class AssumptionSource(StrEnum):
    USER = "user"  # typed in by the user
    PRESET = "preset"  # a named, published preset
    FITTED = "fitted"  # derived from personal history (post-MVP, outside domain)


@dataclass(frozen=True)
class DinAssumptions:
    """Inputs of DIN 33466. Speeds in metres per hour, times in seconds."""

    horizontal_speed_m_h: float
    ascent_rate_m_h: float
    descent_rate_m_h: float
    break_s: float = 0.0
    delay_s: float = 0.0
    source: AssumptionSource = AssumptionSource.USER
    label: str | None = None  # e.g. preset name

    def __post_init__(self) -> None:
        for name in ("horizontal_speed_m_h", "ascent_rate_m_h", "descent_rate_m_h"):
            if not getattr(self, name) > 0:
                raise ValueError(
                    msg(
                        "{name} must be > 0",
                        name=name,
                    )
                )
        for name in ("break_s", "delay_s"):
            if getattr(self, name) < 0:
                raise ValueError(
                    msg(
                        "{name} must be >= 0",
                        name=name,
                    )
                )


# Published reference values of DIN 33466 (also used by the Alpine clubs). They
# describe an average hiker on marked trails, not this user.
DIN_33466_STANDARD = DinAssumptions(
    horizontal_speed_m_h=4000.0,
    ascent_rate_m_h=300.0,
    descent_rate_m_h=500.0,
    source=AssumptionSource.PRESET,
    label="DIN 33466 standard",
)


@dataclass(frozen=True)
class ScenarioBreakdown:
    horizontal_s: float  # distance / horizontal speed
    vertical_s: float  # ascent / ascent rate + descent / descent rate
    moving_s: float  # max(h, v) + min(h, v) / 2
    break_s: float
    delay_s: float

    @property
    def total_s(self) -> float:
        return self.moving_s + self.break_s + self.delay_s


@dataclass(frozen=True)
class DurationScenario:
    label: str  # "faster" | "baseline" | "slower" | "x<multiplier>"
    speed_multiplier: float  # applied to all three speeds
    estimated_duration_s: float  # moving + breaks + delay
    breakdown: ScenarioBreakdown


@dataclass(frozen=True)
class ScenarioInputs:
    """The analysed values the method used (all calculated, never estimated).

    ``steps`` are the 50 m profile bins as (horizontal length m, elevation
    change m), fitted so that their ascent and descent add up to the totals
    (a shortfall spread by length); methods that work
    along the profile (Tobler, Langmuir's descent corrections) need them.
    Empty when the caller has only the totals.
    """

    distance_m: float
    ascent_m: float
    descent_m: float
    steps: tuple[tuple[float, float], ...] = ()


@dataclass(frozen=True)
class TimelinePoint:
    """Estimated moving time from the start to a point of the route (Phase
    14.1): the method applied to the route up to here, per scenario."""

    distance_m: float  # along the profile
    elevation_m: float | None
    # "start" | "top" | "bottom" | "highest" | "turnaround" | "end" | "back"
    kind: str
    moving_s: tuple[float, ...]  # one per speed multiplier, as the scenarios


@dataclass(frozen=True)
class ScenarioResult:
    """Estimated durations of one method on one analysis: a scenario per
    speed multiplier with its breakdown, the assumptions with their source,
    the inputs used, and notes on what the estimate leaves out.

    For a method other than DIN 33466 the speeds in ``assumptions`` were not
    used (``SCENARIO_METHODS[method].uses_din_speeds`` is False): leave them
    out when storing the result, as ALPHA's own reports do.
    """

    method: str
    method_version: str
    assumptions: DinAssumptions
    algorithm_version: str  # of the analysis the inputs came from
    params_hash: str
    inputs: ScenarioInputs
    scenarios: tuple[DurationScenario, ...]  # ordered as the multipliers given
    uncertainty_notes: tuple[str, ...]
    timeline: tuple[TimelinePoint, ...] = ()  # empty without a usable profile
    # Height bands and climbing stretches, baseline scenario (Phase 15.11);
    # None without a usable profile.
    heights: HeightProfile | None = None


class ScenarioInputError(ValueError):
    """The analysis lacks a value the method needs (e.g. unknown ascent)."""


# --- DIN 33466 ----------------------------------------------------------------------


def din33466_breakdown(
    inputs: ScenarioInputs, a: DinAssumptions, speed_multiplier: float = 1.0
) -> ScenarioBreakdown:
    """Walking time by DIN 33466: horizontal and vertical times are computed
    separately; the larger counts in full, the smaller by half."""
    if not speed_multiplier > 0:
        raise ValueError("speed_multiplier must be > 0")
    horizontal = inputs.distance_m / (a.horizontal_speed_m_h * speed_multiplier) * 3600
    vertical = (
        inputs.ascent_m / (a.ascent_rate_m_h * speed_multiplier)
        + inputs.descent_m / (a.descent_rate_m_h * speed_multiplier)
    ) * 3600
    moving = max(horizontal, vertical) + min(horizontal, vertical) / 2
    return ScenarioBreakdown(horizontal, vertical, moving, a.break_s, a.delay_s)


# --- other published methods (Phase 19.2, ADR-046) -----------------------------------
#
# Each uses its own published constants; the speed multiplier scales every
# speed (all times are divided by it), breaks and delay are added unchanged.
# "horizontal" is the time on the flat at the method's flat speed, "vertical"
# the time the method adds (or, on gentle descents, removes) for climbing.

NAISMITH_FLAT_M_H = 5000.0  # 1 h per 5 km
NAISMITH_ASCENT_M_H = 600.0  # 1 h per 600 m of ascent
LANGMUIR_GENTLE_DEG = (5.0, 12.0)  # descents between: 10 min less per 300 m
LANGMUIR_S_PER_M = 600.0 / 300.0  # 10 min per 300 m of descent
TOBLER_MAX_M_H = 6000.0  # W = 6 exp(-3.5 |s + 0.05|) km/h, on paths
TOBLER_FLAT_M_H = 6000.0 * math.exp(-3.5 * 0.05)  # 5.04 km/h at s = 0
# Steepest profile bin Tobler is used on (ADR-047): beyond 100 % its
# exponential gives near-zero speeds, so an elevation spike becomes hours.
# The same limit as AnalysisParams.gradient_outlier_percent's default.
TOBLER_MAX_GRADIENT = 1.0
SWISS_FLAT_M_H = 4000.0  # Schweizer Wanderwege rule of thumb: 15 min per km,
SWISS_ASCENT_M_H = 400.0  # + 15 min per 100 m up,
SWISS_DESCENT_M_H = 800.0  # + 15 min per 200 m down; all added


def _check_multiplier(speed_multiplier: float) -> None:
    if not speed_multiplier > 0:
        raise ValueError("speed_multiplier must be > 0")


def _require_steps(inputs: ScenarioInputs, method: str) -> None:
    if not inputs.steps and (inputs.ascent_m > 0 or inputs.descent_m > 0):
        raise ScenarioInputError(
            msg(
                "{method} works along the elevation profile, which is not "
                "available for this track",
                method=method,
            )
        )


def naismith_langmuir_breakdown(
    inputs: ScenarioInputs, a: DinAssumptions, speed_multiplier: float = 1.0
) -> ScenarioBreakdown:
    """Naismith's rule (1 h per 5 km plus 1 h per 600 m of ascent) with
    Langmuir's descent corrections: per 300 m of descent, 10 min less on
    slopes of 5 to 12 degrees and 10 min more on slopes steeper than 12
    degrees; times are added. The DIN speeds in ``a`` are not used."""
    _check_multiplier(speed_multiplier)
    _require_steps(inputs, "Naismith-Langmuir")
    horizontal = inputs.distance_m / NAISMITH_FLAT_M_H * 3600
    vertical = inputs.ascent_m / NAISMITH_ASCENT_M_H * 3600
    low, high = LANGMUIR_GENTLE_DEG
    for length, change in inputs.steps:
        if change >= 0 or length <= 0:
            continue
        angle = math.degrees(math.atan(-change / length))
        if low <= angle <= high:
            vertical -= -change * LANGMUIR_S_PER_M
        elif angle > high:
            vertical += -change * LANGMUIR_S_PER_M
    horizontal /= speed_multiplier
    vertical /= speed_multiplier
    return ScenarioBreakdown(
        horizontal, vertical, horizontal + vertical, a.break_s, a.delay_s
    )


def tobler_breakdown(
    inputs: ScenarioInputs, a: DinAssumptions, speed_multiplier: float = 1.0
) -> ScenarioBreakdown:
    """Tobler's hiking function on paths, W = 6 exp(-3.5 |s + 0.05|) km/h
    with s the gradient (dh/dx), applied to each 50 m profile bin. The DIN
    speeds in ``a`` are not used."""
    _check_multiplier(speed_multiplier)
    _require_steps(inputs, "Tobler")
    steep = sum(
        1
        for length, change in inputs.steps
        if length > 0 and abs(change / length) > TOBLER_MAX_GRADIENT
    )
    if steep:
        raise ScenarioInputError(
            msg(
                "Tobler is not used on profiles with bins steeper than {limit} % "
                "({n} here); check the elevation (a terrain model may help)",
                limit=f"{TOBLER_MAX_GRADIENT * 100:.0f}",
                n=f"{steep}",
            )
        )
    if inputs.steps:
        moving = (
            sum(
                length / (TOBLER_MAX_M_H * math.exp(-3.5 * abs(change / length + 0.05)))
                for length, change in inputs.steps
                if length > 0
            )
            * 3600
        )
    else:  # flat: no ascent and no descent
        moving = inputs.distance_m / TOBLER_FLAT_M_H * 3600
    horizontal = inputs.distance_m / TOBLER_FLAT_M_H * 3600
    moving /= speed_multiplier
    horizontal /= speed_multiplier
    return ScenarioBreakdown(
        horizontal, moving - horizontal, moving, a.break_s, a.delay_s
    )


def swiss_breakdown(
    inputs: ScenarioInputs, a: DinAssumptions, speed_multiplier: float = 1.0
) -> ScenarioBreakdown:
    """The Schweizer Wanderwege rule of thumb: 15 min per km on the flat,
    plus 15 min per 100 m of ascent and per 200 m of descent; times are
    added. The DIN speeds in ``a`` are not used."""
    _check_multiplier(speed_multiplier)
    horizontal = inputs.distance_m / SWISS_FLAT_M_H * 3600 / speed_multiplier
    vertical = (
        (inputs.ascent_m / SWISS_ASCENT_M_H + inputs.descent_m / SWISS_DESCENT_M_H)
        * 3600
        / speed_multiplier
    )
    return ScenarioBreakdown(
        horizontal, vertical, horizontal + vertical, a.break_s, a.delay_s
    )


@dataclass(frozen=True)
class ScenarioMethod:
    """A registered duration method (``SCENARIO_METHODS[name]``).

    ``description`` has its formula; ``uses_din_speeds`` is True only for
    DIN 33466. The other methods use published speeds of their own: on their
    results only the break, delay, source, and label of ``assumptions``
    apply, and the speeds there are not what the method used.
    """

    name: str
    version: str
    description: str
    breakdown: Callable[[ScenarioInputs, DinAssumptions, float], ScenarioBreakdown]
    label: str = ""  # shown as the assumptions' label (a published method)
    uses_din_speeds: bool = False  # True only for DIN 33466: speeds can be set
    along_profile: bool = False  # needs the profile bins (``steps``)


# Registry of methods by name. A new method (e.g. pace per gradient band) is a new
# entry; where its parameters come from is not the method's concern.
SCENARIO_METHODS: dict[str, ScenarioMethod] = {
    "din33466": ScenarioMethod(
        name="din33466",
        version="1",
        description="DIN 33466 hiking time: max(h, v) + min(h, v) / 2",
        breakdown=din33466_breakdown,
        label="DIN 33466 standard",
        uses_din_speeds=True,
    ),
    "naismith_langmuir": ScenarioMethod(
        name="naismith_langmuir",
        version="1",
        description=(
            "Naismith's rule with Langmuir's descent corrections: 1 h per 5 km "
            "+ 1 h per 600 m up; per 300 m down -10 min at 5-12 degrees, "
            "+10 min above 12 degrees"
        ),
        breakdown=naismith_langmuir_breakdown,
        label="Naismith-Langmuir",
        along_profile=True,
    ),
    "tobler": ScenarioMethod(
        name="tobler",
        version="2",  # 2: refuses bins steeper than 100 % (ADR-047)
        description=(
            "Tobler's hiking function on paths: 6 exp(-3.5 |s + 0.05|) km/h "
            "per 50 m profile bin"
        ),
        breakdown=tobler_breakdown,
        label="Tobler",
        along_profile=True,
    ),
    "swiss": ScenarioMethod(
        name="swiss",
        version="1",
        description=(
            "Schweizer Wanderwege rule of thumb: 15 min per km + 15 min per "
            "100 m up + 15 min per 200 m down"
        ),
        breakdown=swiss_breakdown,
        label="Swiss hiking trails rule of thumb",
    ),
}


def scenario_inputs(summary: TrackSummary) -> ScenarioInputs:
    if summary.ascent_m is None or summary.descent_m is None:
        raise ScenarioInputError(
            msg(
                "ascent and descent are unknown (incomplete elevation); "
                "every duration method needs both"
            )
        )
    return ScenarioInputs(summary.distance_m, summary.ascent_m, summary.descent_m)


def method_inputs(analysis: Analysis) -> ScenarioInputs:
    """The totals and, where the profile is complete, its 50 m bins as steps
    scaled to the totals (the same scaling as the timeline)."""
    base = scenario_inputs(analysis.summary)
    scaled = _scales(analysis)
    if scaled is None:
        return base
    ups, downs, scales = scaled
    return replace(base, steps=_steps(analysis, ups, downs, scales))


def _label(multiplier: float, multipliers: tuple[float, ...]) -> str:
    if multiplier == 1.0:
        return "baseline"
    if len(multipliers) == 3 and 1.0 in multipliers:
        return "faster" if multiplier > 1.0 else "slower"
    return f"x{multiplier:g}"


def run_scenarios(
    analysis: Analysis,
    assumptions: DinAssumptions,
    speed_multipliers: tuple[float, ...] = DEFAULT_SPEED_MULTIPLIERS,
    method: str = "din33466",
    extra_notes: tuple[str, ...] = (),
    timeline_marks: tuple[tuple[float, str], ...] = (),
    height_params: HeightParams | None = None,
) -> ScenarioResult:
    """Apply a registered method to an analysis, once per speed multiplier.

    A multiplier scales all speeds (1.2 = 20 % faster); breaks and delay are
    added unchanged. The range shows sensitivity to pace only.
    """
    if not speed_multipliers:
        raise ValueError("at least one speed multiplier is needed")
    if method not in SCENARIO_METHODS:
        raise ValueError(f"unknown scenario method {method!r}")
    spec = SCENARIO_METHODS[method]
    if not spec.uses_din_speeds:
        # The method has its own published speeds (ADR-046): typed-in or
        # fitted DIN speeds would be silently ignored, so they are refused.
        if assumptions.source is not AssumptionSource.PRESET:
            raise ScenarioInputError(
                msg(
                    "{method} uses its own published speeds; set speeds only "
                    "with DIN 33466",
                    method=spec.label,
                )
            )
        assumptions = replace(assumptions, label=spec.label)
    try:
        inputs = method_inputs(analysis)
    except ScenarioInputError:
        raise ScenarioInputError(
            msg(
                "ascent and descent are unknown (incomplete elevation); "
                "{method} needs both",
                method=spec.label,
            )
        ) from None
    scenarios = tuple(
        DurationScenario(
            label=_label(k, speed_multipliers),
            speed_multiplier=k,
            estimated_duration_s=(b := spec.breakdown(inputs, assumptions, k)).total_s,
            breakdown=b,
        )
        for k in speed_multipliers
    )
    return ScenarioResult(
        method=spec.name,
        method_version=spec.version,
        assumptions=assumptions,
        algorithm_version=analysis.algorithm_version,
        params_hash=analysis.params_hash,
        inputs=inputs,
        scenarios=scenarios,
        uncertainty_notes=_notes(analysis, assumptions, speed_multipliers, spec)
        + extra_notes,
        timeline=timeline(
            analysis, assumptions, speed_multipliers, spec.breakdown, timeline_marks
        ),
        heights=heights(
            analysis,
            assumptions,
            1.0 if 1.0 in speed_multipliers else speed_multipliers[0],
            spec.breakdown,
            height_params,
        ),
    )


def timeline(
    analysis: Analysis,
    assumptions: DinAssumptions,
    speed_multipliers: tuple[float, ...],
    breakdown: Callable[..., ScenarioBreakdown] | None = None,
    marks: tuple[tuple[float, str], ...] = (),
) -> tuple[TimelinePoint, ...]:
    """Moving time from the start to the top of each climb, the bottom of
    each descent, the highest point, and the end (Phase 14.1).

    The method is applied to the route up to each point. Distance, ascent,
    and descent up to a point come from the 50 m profile bins, scaled so that
    their totals equal the route's (the hysteresis ascent of the analysis):
    the last point therefore equals the scenario's moving time. Breaks and
    delay are not placed along the route. Empty without complete elevation.

    ``marks`` are extra points (distance on the profile, kind), e.g. the
    turnaround of a route with a way back (Phase 15); each goes to the bin
    whose end is nearest and takes the place of a point named there.
    """
    calc = breakdown or din33466_breakdown
    bins = analysis.profile
    scaled = _scales(analysis)
    if scaled is None:
        return ()
    ups, downs, (scale_d, scale_up, scale_down) = scaled

    # Points at bin ends: index -> kind (the first named wins).
    kinds: dict[int, str] = {}
    for c in analysis.climbs:
        kinds.setdefault(c.end_bin, "top" if str(c.direction) == "up" else "bottom")
    known = [(b.ele_end_m, i) for i, b in enumerate(bins) if b.ele_end_m is not None]
    if known:
        kinds.setdefault(max(known)[1], "highest")
    kinds.setdefault(len(bins) - 1, "end")
    ends = [b.end_distance_m for b in bins]
    for distance, kind in marks:
        kinds[min(range(len(ends)), key=lambda i: abs(ends[i] - distance))] = kind

    steps = _steps(analysis, ups, downs, (scale_d, scale_up, scale_down))

    def point(
        distance: float,
        up: float,
        down: float,
        ele: float | None,
        kind: str,
        upto: int = 0,
    ) -> TimelinePoint:
        inputs = ScenarioInputs(
            distance * scale_d, up * scale_up, down * scale_down, steps[:upto]
        )
        return TimelinePoint(
            distance,
            ele,
            kind,
            tuple(calc(inputs, assumptions, k).moving_s for k in speed_multipliers),
        )

    points = [point(0.0, 0.0, 0.0, bins[0].ele_start_m, "start")]
    up = down = 0.0
    for i, b in enumerate(bins):
        up += ups[i]
        down += downs[i]
        if i in kinds:
            points.append(
                point(b.end_distance_m, up, down, b.ele_end_m, kinds[i], i + 1)
            )
    return tuple(points)


def _steps(
    analysis: Analysis,
    ups: list[float],
    downs: list[float],
    scales: tuple[float, float, float],
) -> tuple[tuple[float, float], ...]:
    scale_d, scale_up, scale_down = scales
    return tuple(
        (b.length_m * scale_d, u * scale_up - d * scale_down)
        for b, u, d in zip(analysis.profile, ups, downs, strict=True)
    )


def _fit_to_total(
    values: list[float], lengths: list[float], total: float
) -> list[float]:
    """Per-bin ascent (or descent) made to add up to the route's total.

    More than the total (the bins see noise the hysteresis ignores) is
    scaled down. Less than the total is the small ups and downs that cancel
    inside a 50 m bin: the rest is spread along the way by bin length, not
    multiplied onto the few bins that happen to show it, which would turn a
    3 m dip into a cliff (UX session 2026-12-27)."""
    have = sum(values)
    if have >= total:
        return [v * total / have if have > 0 else 0.0 for v in values]
    length = sum(lengths)
    if length <= 0:
        return list(values)
    rest = total - have
    return [v + rest * w / length for v, w in zip(values, lengths, strict=True)]


def _scales(
    analysis: Analysis,
) -> tuple[list[float], list[float], tuple[float, float, float]] | None:
    """Per bin ascent and descent fitted to the route's totals
    (``_fit_to_total``), and the scales (distance, up, down) the callers
    apply: the distance scale, and 1 for both climbs, which are already
    fitted. None without complete elevation."""
    bins = analysis.profile
    s = analysis.summary
    if not bins or s.ascent_m is None or s.descent_m is None:
        return None
    changes = [b.ele_change_m for b in bins]
    if any(c is None for c in changes):
        return None
    lengths = [b.length_m for b in bins]
    ups = _fit_to_total(
        [max(c, 0.0) for c in changes if c is not None], lengths, s.ascent_m
    )
    downs = _fit_to_total(
        [max(-c, 0.0) for c in changes if c is not None], lengths, s.descent_m
    )
    total_d = bins[-1].end_distance_m
    return ups, downs, (s.distance_m / total_d if total_d > 0 else 0.0, 1.0, 1.0)


def heights(
    analysis: Analysis,
    assumptions: DinAssumptions,
    speed_multiplier: float = 1.0,
    breakdown: Callable[..., ScenarioBreakdown] | None = None,
    params: HeightParams | None = None,
) -> HeightProfile | None:
    """Height bands and climbing stretches (Phase 15.11) with the method's
    moving time up to each bin boundary, as in the timeline."""
    scaled = _scales(analysis)
    moving = moving_at_bin_ends(analysis, assumptions, speed_multiplier, breakdown)
    if scaled is None or moving is None:
        return None
    ups, downs, (scale_d, _, _) = scaled
    return height_profile(analysis.profile, scale_d, (ups, downs), list(moving), params)


def bins_inputs(analysis: Analysis, start: int, stop: int) -> ScenarioInputs | None:
    """The inputs of profile bins ``start`` to ``stop - 1`` on their own,
    scaled to the route's totals as the timeline's are. None without
    complete elevation."""
    scaled = _scales(analysis)
    if scaled is None:
        return None
    ups, downs, (scale_d, scale_up, scale_down) = scaled
    steps = _steps(analysis, ups, downs, (scale_d, scale_up, scale_down))
    return ScenarioInputs(
        sum(length for length, _ in steps[start:stop]),
        sum(ups[start:stop]) * scale_up,
        sum(downs[start:stop]) * scale_down,
        steps[start:stop],
    )


def moving_at_bin_ends(
    analysis: Analysis,
    assumptions: DinAssumptions,
    speed_multiplier: float = 1.0,
    breakdown: Callable[..., ScenarioBreakdown] | None = None,
) -> tuple[float, ...] | None:
    """The method's moving time from the start to every profile bin's end,
    0 first: the timeline's rule (the method applied to the route up to the
    point, with the bins scaled to the route's totals) at every bin. None
    without complete elevation; ``ScenarioInputError`` if the method refuses
    the profile."""
    calc = breakdown or din33466_breakdown
    scaled = _scales(analysis)
    if scaled is None:
        return None
    ups, downs, (scale_d, scale_up, scale_down) = scaled
    steps = _steps(analysis, ups, downs, (scale_d, scale_up, scale_down))
    moving = [0.0]
    up = down = 0.0
    for i, (b, u, d) in enumerate(zip(analysis.profile, ups, downs, strict=True)):
        up += u
        down += d
        inputs = ScenarioInputs(
            b.end_distance_m * scale_d,
            up * scale_up,
            down * scale_down,
            steps[: i + 1],
        )
        moving.append(calc(inputs, assumptions, speed_multiplier).moving_s)
    return tuple(moving)


def implied_speed_multiplier(
    inputs: ScenarioInputs,
    assumptions: DinAssumptions,
    observed_moving_s: float,
    method: str = "din33466",
) -> float | None:
    """The speed multiplier at which the method's moving time equals an observed
    moving time. Every method's moving time scales exactly with 1 / multiplier,
    so this is a ratio, not a fit. One observation is a reference point, not a
    personal model. ``None`` if either time is zero or not positive."""
    baseline = SCENARIO_METHODS[method].breakdown(inputs, assumptions, 1.0).moving_s
    if observed_moving_s <= 0 or baseline <= 0:
        return None
    return baseline / observed_moving_s


def _notes(
    analysis: Analysis,
    a: DinAssumptions,
    multipliers: tuple[float, ...],
    spec: ScenarioMethod | None = None,
) -> tuple[str, ...]:
    notes = [
        "Estimates follow from the stated assumptions only. Real time also "
        "depends on terrain, weather, snow, load, fitness, route-finding, and "
        "breaks.",
    ]
    if spec is not None and not spec.uses_din_speeds:
        notes.append(
            msg(
                "'{label}' is a published method with its own fixed "
                "speeds; it describes no particular hiker.",
                label=a.label,
            )
        )
    elif a.source is AssumptionSource.PRESET:
        notes.append(
            msg(
                "'{label}' are published reference values for an average hiker "
                "on marked trails, not personal values.",
                label=a.label,
            )
        )
    if a.source is AssumptionSource.FITTED:
        notes.append(
            msg(
                "'{label}' are fitted from your own recorded activities; they "
                "describe how you walked then, under those conditions and "
                "efforts.",
                label=a.label,
            )
        )
    # Fitted assumptions explain their own range (the caller adds the note).
    if len(multipliers) > 1 and a.source is not AssumptionSource.FITTED:
        notes.append(
            msg(
                "The range ({min}x to {max}x speed) shows sensitivity to pace "
                "only, not to delays or conditions.",
                min=f"{min(multipliers):.3g}",
                max=f"{max(multipliers):.3g}",
            )
        )
    steep_m = sum(
        metres
        for band, metres in analysis.gradient_distribution.items()
        if band in ("< -25", "25..40", ">= 40")
    )
    if steep_m > 0 and (spec is None or not spec.along_profile):
        notes.append(
            msg(
                "{steep_m} km of the route is steeper than 25 %. The method uses "
                "only total distance, ascent, and descent, so steepness beyond "
                "that is not modelled.",
                steep_m=f"{steep_m / 1000:.2f}",
            )
        )
    if a.break_s == 0:
        notes.append("No breaks are included (break time 0).")
    return tuple(notes)


def din_assumptions(
    horizontal_speed_m_h: float | None = None,
    ascent_rate_m_h: float | None = None,
    descent_rate_m_h: float | None = None,
    break_s: float = 0.0,
    delay_s: float = 0.0,
) -> DinAssumptions:
    """DIN 33466 standard speeds unless any speed is given; then the assumptions
    are labelled as the user's own. Breaks and delay are always the user's."""
    preset = DIN_33466_STANDARD
    overridden = any(
        v is not None for v in (horizontal_speed_m_h, ascent_rate_m_h, descent_rate_m_h)
    )
    return DinAssumptions(
        horizontal_speed_m_h=(
            preset.horizontal_speed_m_h
            if horizontal_speed_m_h is None
            else horizontal_speed_m_h
        ),
        ascent_rate_m_h=preset.ascent_rate_m_h
        if ascent_rate_m_h is None
        else ascent_rate_m_h,
        descent_rate_m_h=(
            preset.descent_rate_m_h if descent_rate_m_h is None else descent_rate_m_h
        ),
        break_s=break_s,
        delay_s=delay_s,
        source=AssumptionSource.USER if overridden else preset.source,
        label=None if overridden else preset.label,
    )


# --- clock times from a start time (Phase 15.8) -------------------------------------

DAY_S = 86_400.0


def parse_start_time(text: str) -> float:
    """``"HH:MM"`` (24 h) -> seconds after midnight. Raises ``ValueError``."""
    hours, sep, minutes = text.strip().partition(":")
    if (
        not sep
        or not hours.isdigit()
        or not minutes.isdigit()
        or len(minutes) != 2
        or not 0 <= int(hours) <= 23
        or not 0 <= int(minutes) <= 59
    ):
        raise ValueError(
            msg(
                "start time must be HH:MM (00:00 to 23:59), not {text}",
                text=f"{text!r}",
            )
        )
    return int(hours) * 3600.0 + int(minutes) * 60.0


def format_clock(seconds: float) -> str:
    """Seconds after midnight of the start day -> ``"HH:MM"``, with ``"+1 d"``
    from the next day on (rounded to the minute)."""
    minutes = round(seconds / 60)
    days, minutes = divmod(minutes, 24 * 60)
    text = f"{minutes // 60:02d}:{minutes % 60:02d}"
    return text if days == 0 else f"{text} +{days} d"


def clock_times(
    result: ScenarioResult, start_s: float
) -> tuple[tuple[float, ...], ...]:
    """Estimated clock time at each timeline point, per scenario, in seconds
    after midnight of the start day (above ``DAY_S`` on the next day).

    Breaks and delay are not tied to places: they are spread in proportion
    to the moving time up to each point, so the end equals the start plus
    the scenario's estimated duration. Wall-clock arithmetic: a change of
    daylight saving time during the hike is not taken into account.
    """
    if not 0 <= start_s < DAY_S:
        raise ValueError("start_s must be within one day")
    out = []
    for p in result.timeline:
        row = []
        for s, moving in zip(result.scenarios, p.moving_s, strict=True):
            b = s.breakdown
            share = moving / b.moving_s if b.moving_s > 0 else 0.0
            row.append(start_s + moving + (b.break_s + b.delay_s) * share)
        out.append(tuple(row))
    return tuple(out)
