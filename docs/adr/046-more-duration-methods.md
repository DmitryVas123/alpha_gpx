# ADR-046: Published duration methods beside DIN 33466

-   Status: Accepted
-   Date: 2026-12-12
-   Phase: 19.2

## Context

ALPHA estimated durations with one method, DIN 33466 (ADR-005), with
preset, typed, or fitted speeds. Whether DIN suits a hiker, or suits
hiking in general better than other published rules, cannot be judged
without alternatives. The dataset project (ADR-045, Project_Backlog.md)
will compare methods on public hikes; 19.3 compares them on the owner's
activities. The scenario registry (`SCENARIO_METHODS`) was built for
more methods but held only DIN.

## Decision

Three published methods are added, each with its constants as published,
a version, a description, and a breakdown:

| Name | Rule | Works on | Source |
|---|---|---|---|
| `naismith_langmuir` | 1 h per 5 km + 1 h per 600 m of ascent; per 300 m of descent 10 min less on slopes of 5 to 12°, 10 min more above 12°; times added | the 50 m profile bins (slope of each descending bin) | Naismith (1892); Langmuir, *Mountaincraft and Leadership* (1984), as summarised in [Naismith's rule](https://en.wikipedia.org/wiki/Naismith%27s_rule) |
| `tobler` | W = 6 e^(−3.5 \|s + 0.05\|) km/h with s = dh/dx, on paths (no off-path factor) | each 50 m profile bin | Tobler (1993), [Tobler's hiking function](https://en.wikipedia.org/wiki/Tobler%27s_hiking_function) |
| `swiss` | 15 min per km + 15 min per 100 m up + 15 min per 200 m down; times added | totals | [Schweizer Wanderwege, Wanderzeit](https://www.schweizer-wanderwege.ch/de/wissen/signalisation/wanderzeit) (the rule of thumb, breaks not included) |

-   **Along the profile:** methods that depend on the slope get the
    profile bins as steps (horizontal length, elevation change), scaled so
    that they add up to the route's distance, ascent, and descent, exactly
    as the timeline scales them (Phase 14.1). The timeline and
    the height bands apply the method to the steps up to each point, so
    the last point equals the estimate. Without a complete profile these
    methods raise `ScenarioInputError` instead of falling back to totals.
-   **Breakdown:** `horizontal` is the time on the flat at the method's
    flat speed; `vertical` is what the method adds for the slope (for
    Tobler and Langmuir it can be small or negative on gentle descents);
    `moving = horizontal + vertical`. DIN keeps `max + min / 2`.
-   **Speeds:** these methods have fixed published speeds. Typed DIN speeds
    or fitted personal speeds are refused (`ScenarioInputError`, API 422
    `INVALID_PARAMS`, CLI exit 2) rather than silently ignored. The speed
    multiplier, breaks, and delay apply to every method: every method's
    moving time scales exactly with 1 / multiplier, so the implied
    multiplier of an observed activity is a ratio for each of them.
-   **Report** (format 45): `method` gains `label` and `description`;
    `assumptions` keeps `source` `preset` with the method's label, and its
    three speeds are `null` for a method with its own speeds.
-   **Where:** `alpha scenarios --method`, `GET /tracks/{id}/scenarios
    ?method=`, a "Method" choice on the Scenarios tab, and
    `alpha.library` (the registry). DIN stays the default everywhere; the
    printable sheet, the GPX export, trips, pacing, and personal fits stay
    on DIN.
-   **Explanations:** the templates describe DIN 33466 only (ADR-020); for
    another method the page says so instead of offering an explanation.

## Not chosen

-   **The official Swiss formula** (a polynomial of degree 15 in the
    gradient, used on Swiss signposts since 2006): its constants are not
    published on the Schweizer Wanderwege page, and copying them from a
    secondary source would not be verifiable. The published rule of
    thumb is used instead.
-   **Munter's method:** the roadmap named it, but no primary source for a
    walking-time rule by Munter was found; it is better known for ski
    touring and avalanche planning.
-   **Tranter's corrections** (fitness and fatigue): a table, not a
    formula; fatigue is an open item of its own (ADR-024).
-   **Tobler off-path (× 3/5):** ALPHA does not know whether a route is on
    a path; paths from OpenStreetMap (ADR-025) could choose it later.

## Consequences

-   A user can compare four published estimates for a plan; none is
    called better here. 19.3 measures each one's error on the owner's
    recorded activities, validated by route (below).
-   The methods describe average hikers; the notes say so for each.
-   New tests check each method against hand-computed values from the
    sources, the speed multiplier, the profile requirement, that slower is
    never shorter, and that the timeline ends at the estimate.

## On the recorded hikes (Phase 19.3)

Each method's moving time at its published speeds is compared with the
recorded moving time of the activities in the personal fit (ADR-016):

-   **as published**: the median of method / recorded - 1, observed;
-   **with a personal factor**: one multiplier per method, fitted and
    validated by leaving one route out, exactly as model 1 is on DIN.

A factor absorbs a method's overall bias, so the validated error shows
how well the *shape* of a method (how it weighs distance, ascent and
descent) fits the hikes. Below 5 routes nothing is validated and no
method is named. Errors within 1 point of the lowest count as equal,
because with few routes a smaller difference is noise.

Measured (2026-12-12):

| Data | Routes | As published (DIN / N–L / Tobler / Swiss) | Validated error (same order) |
|---|---|---|---|
| Owner's activities | 5 | +46 % / +7 % / +1 % / +64 % | 3 % / 4 % / 3 % / 5 % |
| Synthetic demo profile | 14 | +56 % / −4 % / −10 % / +58 % | 10 % / 12 % / 10 % / 10 % |

With a personal factor the four methods are within a few points of each
other on both sets; as published they differ by up to 60 points. The
dataset project will measure this on many hikers.

## Revision (2026-12-28): fitting the profile steps to the totals

The methods that work along the profile (Tobler, Langmuir's corrections,
and every method's timeline) take the 50 m bins as steps, fitted so that
their ascent and descent add up to the route's totals. A bin records only
its net change, so small ups and downs inside a bin cancel out, while the
3 m hysteresis of the totals counts them. Until now the fit multiplied
each bin's ascent and descent by total / sum of the bins. On a mostly
uphill walk of the UX session the bins showed 3.2 m of descent against a
total of 69 m: every falling bin was multiplied by 21, a 2.7 m dip became
−115 %, and Tobler refused the walk as "steeper than 100 %".

From algorithm 0.3.2 a shortfall (the bins show less than the total) is
spread over all bins by their length, as the undulations it stands for
are; an excess (the bins show more) is still scaled down. A step's net
change then stays close to the measured one. `_fit_to_total` in
`alpha.domain.scenarios`; `tests/unit/test_duration_methods.py` has a
steady 15 % climb with 4 m waves every 40 m, whose steps stay below 35 %.
