# ADR-048: A stretch of the profile

-   Status: Accepted
-   Date: 2026-12-15
-   Phase: 20.2

## Context

Route planners and activity apps let a hiker mark part of the elevation
profile and read that part's distance, ascent, and gradient; activity
apps add its time. ALPHA showed numbers only for the whole track, its
climb sections (ADR-012), and pacing's equal parts (ADR-033). A hiker who
wants "the climb after the hut" or "the last 3 km" had to estimate them
from the profile by eye.

The page computes nothing (CLAUDE.md §4): it draws reports. So the page
can only send the chosen range; the numbers must come from the domain.

## Decision

-   **Server-side:** `alpha.domain.stretch.stretch(track, analysis,
    from_m, to_m)`, a report (`stretch_report`, format 48), `GET
    /tracks/{id}/stretch?from_m=&to_m=`, and `alpha stretch ID --from-km
    --to-km`. The page sends the range and draws the report.
-   **Widened to whole profile bins:** the stretch covers every 50 m bin
    the request touches. The profile is drawn from these bins, so the
    shaded part and the numbers agree, and time and gradient need no new
    interpolation. The page shows the widened range.
-   **Ascent and descent as for the whole track:** the summary's
    hysteresis (ADR-004) on the points inside the stretch, per source
    segment, with the elevation interpolated at a cut inside a source
    segment. Over the whole track this gives exactly the summary's
    ascent, descent, lowest and highest point (a unit test pins it).
-   **Net change and gradient from the bins:** the gradient of the
    profile (ADR-009), so the average matches the colours under it.
-   **Time from the bins:** elapsed time and moving time per bin, as in
    pacing (ADR-033); unknown for a planned route.
-   **Warnings:** the analysis warnings that point at points or bins in
    the stretch are counted there, so a spike (ADR-047) shows where it
    is.
-   **Page:** a drag across the profile (pointer events: mouse, pen, a
    sideways swipe; vertical swipes still scroll, `touch-action: pan-y`)
    or from and to typed in km. The stretch is shaded on the profile and
    drawn wide under the track on the map.

## Not chosen

-   **Summing on the page:** the page would calculate, and its ascent
    (bin changes) would not match the summary's definition.
-   **Ascent from the bins' changes:** each bin's net change hides ups
    and downs inside it, so a stretch's ascent would be lower than the
    same stretch measured on its points; pacing's scaled bin ascent
    (Phase 14.1) adds up to the totals only over the whole track.
-   **Exact cut points without widening:** time and gradient would need
    interpolation inside a bin, for a difference of at most 50 m at each
    end that the profile cannot show at its scale.
-   **Estimated time for a stretch of a plan:** that is a scenario with
    method, assumptions, and breakdown (CLAUDE.md §5); the scenario
    timeline already gives times along the way.

## Consequences

-   A stretch's ascent can differ slightly from the sum of its parts:
    hysteresis is not additive at a cut (a wiggle below the 3 m threshold
    can be confirmed on one side of the cut and not on the other).
-   A stretch shorter than a bin shows the whole bin.
-   Nothing is stored, and no coordinates leave the backend: the map
    draws the stretch from the geometry it already has (ADR-022).
