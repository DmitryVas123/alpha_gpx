# ADR-047: Elevation spikes stay out of personal fits; Tobler refuses bins steeper than 100 %

-   Status: Accepted
-   Date: 2026-12-15
-   Phase: 20.1

## Context

ALPHA flags elevation spikes (`ELEVATION_SPIKE_DETECTED`: a step changes
elevation faster than 3 m/s, DATA_MODEL.md §8) and steep profile bins
(`GRADIENT_OUTLIER`: a 50 m bin steeper than 100 %, ADR-009), but kept
using such activities everywhere: "flagged, not yet excluded".

The dataset project ([alpha_dataset](https://github.com/DmitryVas123/alpha_dataset),
ALPHA 0.5.0 through `alpha.library`, ADR-045) measured what that costs on
the HikeAlong log (131 watch-recorded hikes by one hiker, 29 route groups,
CC BY 4.0). 25 hikes (19 %) carry `ELEVATION_SPIKE_DETECTED` in their
recorded elevation:

| | All 131 | Without the 25 spiked | With COP30 elevation |
|---|---|---|---|
| DIN 33466: fitted factor | ×1.63 | ×1.39 | |
| DIN 33466: error, route left out | 15.3 % | 4.4 % | 5.1 % |
| Tobler: fitted factor | ×4.05 | ×0.98 | |
| Tobler: error, route left out | 75.6 % | 4.6 % | 5.1 % |
| Tobler as published, 95th percentile | +5.5 · 10¹¹ % | +10.4 % | |

A spike of h metres adds about 2h to ascent and descent, so every method
gives too much time. Tobler is worse: its speed falls exponentially with
the gradient, so one bin of a few hundred percent becomes hours, and the
95th percentile of its error is meaningless. Without the spiked hikes, the
four methods are within 0.6 points of each other.

ALPHA's own personal fit (`sample_from_summary`) did not look at the
warnings, so a spiked activity entered the fit and the method comparison
(19.3) unnoticed.

The owner's data, counted on 2026-12-15: none of the 7 activities has a
spike in its recorded elevation (steepest bin 70 %); with COP30, one hard
activity (outside the normal-effort fit) has one spike step, where a fast
GPS step meets steep terrain. The one stored plan's steepest bin is 45 %.

## Decision

-   **Personal fits:** an activity whose analysis carries a warning in
    `BaselineParams.exclude_warnings` (default `ELEVATION_SPIKE_DETECTED`)
    is not a sample. It is listed as excluded with the reason ("elevation
    spikes (n step(s)) in the elevation used"); on recorded elevation a
    terrain model (`alpha enrich`) usually removes them.
    The warnings come from the elevation series the fit uses: with a
    terrain model, recorded spikes do not count. This covers model 1,
    model 2, effort groups, context factors and the method comparison,
    which all use the same samples. `sample_from_summary` takes the
    analysis warnings (`warnings=`, default none, so earlier callers keep
    their results).
-   **Tobler** (version 2) raises `ScenarioInputError` when a profile bin
    is steeper than 100 % (`TOBLER_MAX_GRADIENT`, the default of
    `gradient_outlier_percent`), up or down, with the number of such bins.
    Nothing is clipped. In the method comparison such an activity is
    listed under "not compared".

## Not chosen

-   **Clipping or smoothing spikes:** values are never clipped silently
    (CLAUDE.md §5); a terrain model already gives spike-free elevation.
-   **Excluding on `GRADIENT_OUTLIER` in fits:** steep bins also come from
    real steep ground and 1 m rounding in planners; not measured as a
    problem for DIN.
-   **Guarding Naismith–Langmuir and DIN:** both are linear in the
    elevation change; a spike makes them too slow, like any too-large
    ascent, which the fit exclusion covers for activities.
-   **A smaller spike count as the limit:** one spike step can add 200 m;
    no count was measured to be harmless. The parameter allows a sweep.

## Consequences

-   Fits on recorded elevation can have fewer activities; each left-out
    one says why and how to keep it (a terrain model).
-   For the owner's data the fits do not change (no spikes in the fitted
    activities). With COP30, the one hard activity with a spike step is
    now listed as left out for the spike instead of for its effort, so it
    no longer appears in the effort comparison (ADR-018) on that series.
-   The Tobler guard was not measured on its own: on the HikeAlong log
    every hike with a bin above 100 % is expected to be among the 25
    spiked ones. The dataset project can check both rules against ALPHA
    0.6.0.

## Finding (2026-12-28): GPS jumps stay in the fits

The UX session asked whether activities with `GPS_JUMP_DETECTED` should
leave the fits as spiked ones do. On the HikeAlong log (131 hikes, ALPHA's
own `fit_speed_multiplier` with route-grouped validation), 113 hikes carry
the warning, mostly one or two steps of 5–20 m; the jump distance is a
median 0.6 % of a hike (95th percentile 6.1 %).

| Hikes left out | Hikes, routes | DIN factor | Error, route left out |
|---|---|---|---|
| none | 106, 29 | ×1.393 | 4.4 % |
| jumps over 5 % of the distance | 97, 26 | ×1.370 | 4.5 % |
| jumps over 2 % | 82, 24 | ×1.363 | 4.7 % |

Leaving them out costs routes and does not lower the error, so GPS jumps
stay in: flagged, their distance kept as recorded (never dropped
silently), and "Check data" now says so instead of "the analysis handles
them".
