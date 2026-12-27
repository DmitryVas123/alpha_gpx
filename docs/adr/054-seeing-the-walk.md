# ADR-054: Seeing the walk, and pace along the way

-   Status: Accepted
-   Date: 2026-12-27
-   Phase: 24.1

## Context

Phase 24 adds pictures and animations to the page: a profile coloured by
pace, time against distance, the duration methods along one hike, a
replay, a race of earlier walks over a named stretch, and a time slider on
the map of all hikes. Pictures and moving pictures persuade more than
tables do. They also leave out users who can't see colour or motion, and
they make it tempting to put numbers or coordinates where they haven't
been before. The rules below apply to every step of the phase, and are
fixed before the first picture.

The first picture, step 24.1, colours the profile line by pace. One
profile bin (50 m) is about a minute of walking. Its own speed factor is
mostly noise: a GPS point a few metres off, a step that the moving detector
counted as stopped. The value has to be smoothed over a window, and the
range that noise alone gives has to be known before a stretch is called
slower or faster.

## Decision

### Rules for every picture of Phase 24

-   **A static twin:** every animation has a static chart or table with
    the same values; no number is only in motion and no value is only in a
    colour.
-   **Motion on request:** nothing moves until the user presses Play; with
    the system's "reduce motion" setting the page steps instead of
    animating.
-   **Labels:** replayed times are *recorded*, method times *estimated*.
    A picture never says which method is "right" or that a route is safe,
    and differences are shown as differences, not as verdicts.
-   **Coordinates as today:** only through `GET /tracks/{id}/geometry` and
    `GET /map/tracks` (ADR-022, ADR-049). New reports carry distances and
    times only, and the privacy test requests every new route.
-   **No new library and no download:** plain SVG and the vendored
    MapLibre; every text through `t()` with its German entry.

### Pace along the way

`alpha.domain.pacing.pace_along(track, analysis, params)`, and
`Pacing.along` in the pacing report:

-   **Per bin:** the DIN 33466 standard time of the bin (its distance, and
    its elevation change scaled to the activity's ascent and descent as the
    parts are, §7.15), and its recorded moving time (ADR-007, as the parts).
-   **Smoothed:** the speed factor of bin *i* is the summed standard time
    over the summed moving time of the bins whose midpoints lie within
    `window_m / 2` of bin *i*'s. Summing before dividing weights each bin
    by its time, so a bin of 20 s doesn't count as much as one of 2 min.
    Null where the window has no moving time.
-   **Against the walk's own pace:** the ratio is that factor over the
    walk's factor (the same sum over every bin). A fit hiker is faster
    than the standard everywhere; the question here is where they were
    slower or faster *than on the rest of this hike* for the terrain.
-   **Classes:** `slower` below 0.94, `faster` above 1.05, `usual`
    between (`PACE_ALONG_CHANCE`). The range belongs to the default window
    (`PACE_WINDOW_M = 250 m`): with another `window_m` the ratios are
    reported, but no class and no `chance_range`.
-   **Unknown** (`along` is null) for a planned route, a walk without
    moving time, and a track with any bin of unknown elevation.
-   **On the page:** the profile line on Map & profile is drawn in the
    class's colour, and thicker where it isn't usual, with a legend. The
    twin is a list of the slower and faster stretches under "Along the
    way" on the Overview tab; the command line prints the same list.
    Plans keep the plain line.

### Measurements

`scripts/eval_pace_along.py`: 30 invented loops per kind and seed
(`synthetic_hikes.invented_path`, 10–15 km, ±400 m per climb), five seeds.
Each walk takes the DIN 33466 standard time per step, times a day factor
(`exp(N(0, 0.06)) / U(1.2, 1.6)`), times a slowdown on one kilometre at a
random place: none ("steady"), 1.25 times as long ("slow-20"), or 1 / 0.9
times as long ("slow-10"). Points every 5 m with GPS noise, as the other
evaluations. Hikers walk at 1.2–1.6 times the standard pace: at the
standard pace, a 28 % climb is about 0.3 m/s, ADR-007's moving threshold,
and the evaluation would measure the moving detector instead.

Steady walks, 5–95 % of all their bins' ratios, and the slowdowns found
(the lowest ratio in the slow kilometre below the steady 5 %):

| Window | Steady 5–95 % (seeds 1–5) | slow-20 found | slow-10 found | slow-20: slower outside the km (median) |
|---|---|---|---|---|
| 100 m | 0.940–1.061 | 150 / 150 | 149 / 150 | 25–150 m |
| **250 m** | **0.942–1.050** | **149 / 150** | **149 / 150** | **100–150 m** |
| 500 m | 0.943–1.039 | 145 / 150 | 149 / 150 | 200–300 m |
| 1000 m | 0.944–1.038 | 142 / 150 | about 142 / 150 | 350–600 m |

At 250 m, the five seeds' steady ranges run from 0.942–0.963 at the low
end and 1.034–1.050 at the high end; (0.94, 1.05) covers all five. The
slow kilometre's lowest ratio has a median of about 0.80 for slow-20 and
0.89 for slow-10. The smaller window finds the slowdown as often and
blurs it less, but its range is wider at the top (1.061) and it flickers
on single bins; the wider windows blur the slowdown into its neighbours
by 200–600 m and miss more of them. 250 m is about four minutes of
walking.

### Limitation: slow steep climbing

The moving time comes from ADR-007's threshold of 0.3 m/s. Very slow
climbing on steep ground (on the invented loops, climbs steeper than
20 %) can fall below it and count as not moving. That stretch then has
too little moving time and shows as faster, and because the walk's factor
rises with it, the rest of the walk shows as slower. Without climbs
steeper than 20 % the steady range at 250 m is 0.941–1.029 on seed 1;
with them, single steady walks have up to 50–80 % of their way outside
the range (median 4–6 %). A report note says so. Changing the moving
detector is ADR-007's decision, not this one's.

## Alternatives

-   **Colour by the speed factor against the DIN standard** (×1 = the
    standard hiker): every bin of a fit hiker would be "fast", and the
    colour would show fitness, not where the walk changed.
-   **Colour by speed in km/h:** mostly shows the gradient, which the
    strip under the profile already shows.
-   **Median of the bins' own factors in the window:** robust to one odd
    bin, but bins of a few seconds count as much as bins of minutes.
-   **A window in points or in minutes:** CLAUDE.md §5 asks for metres or
    seconds; metres keep the window the same on the profile, which is
    drawn over distance.

## Consequences

-   Report format 52: the pacing report gains `along`.
-   `PacingParams.window_m` (100–5000 m) is a parameter; only the default
    window has classes.
-   The range is from generated walks only, as ADR-033's and ADR-034's.
    Real walks will show whether it holds.
-   The later steps of Phase 24 follow the rules above; each new report
    names its provenance (`recorded`, `estimated`, `calculated`).
