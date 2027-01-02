# ADR-054: Seeing the walk, and pace along the way

-   Status: Accepted
-   Date: 2026-12-27
-   Phase: 24.1; the methods along one hike: 24.3; the replay: 24.4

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

The slow steps into and out of a stop do the same (UX session, 24.7): the
250 m around a stop can show as faster. The note says so too.

The walk's own factor and the windows add DIN 33466 time 50 m at a time,
each bin on its own terrain; the three parts of the pacing report take
the DIN time of each part as a whole. The two are not the same number
(DIN's max + min/2 does not add up), so the window's reference is not
printed next to the parts' factors; only the ratio is shown.

### The duration methods along one hike (24.3)

`alpha.domain.methods_along.methods_along(analysis, track)` and the
report of DATA_MODEL §7.23. Every registered method's moving time from
the start at every bin's end, by the timeline's rule, and an activity's
recorded moving time at the same points. On the map the line is coloured
by how far the methods are apart in each kilometre, and one method's full
hours are marked; under the profile, each method's time minus DIN 33466
against distance.

-   **How far apart:** per kilometre, the slowest method's time over the
    fastest's, each method applied to **the kilometre on its own**. DIN
    33466's max(h, v) + min(h, v) / 2 is not additive: on the test hike
    of `tests/unit/test_methods_along.py` its time from the start grows
    by only 450 s over the flat kilometre after the climb (h catching up
    with v), against 900 s for that kilometre on its own. The growth would
    have marked that kilometre as one where the methods are twice apart.
-   **Classes:** the ratio is a calculation, not a measurement, so it has
    no chance range; the classes follow what the methods' rules give for
    a kilometre at one gradient (published speeds, minutes):

    | Gradient | DIN 33466 | Naismith-Langmuir | Tobler | Swiss | Slowest / fastest |
    |---|---|---|---|---|---|
    | −30 % | 43.5 | 22.0 | 24.0 | 37.5 | 1.98 |
    | −20 % | 31.5 | 5.3 | 16.9 | 30.0 | 5.91 |
    | −12 % | 22.2 | 8.0 | 12.8 | 24.0 | 3.00 |
    | −8 % | 19.8 | 12.0 | 11.1 | 21.0 | 1.89 |
    | −4 % | 17.4 | 12.0 | 10.4 | 18.0 | 1.74 |
    | 0 % | 15.0 | 12.0 | 11.9 | 15.0 | 1.26 |
    | +4 % | 19.0 | 16.0 | 13.7 | 21.0 | 1.53 |
    | +8 % | 23.5 | 20.0 | 15.8 | 27.0 | 1.71 |
    | +12 % | 31.5 | 24.0 | 18.1 | 33.0 | 1.82 |
    | +20 % | 47.5 | 32.0 | 24.0 | 45.0 | 1.98 |
    | +30 % | 67.5 | 42.0 | 34.0 | 60.0 | 1.98 |

    `close` below 1.5 is about flat ground, where only the published flat
    speeds (4 to 5 km/h) differ; `apart` from 1.5 to 2 is most climbing
    and gentle descents; `far` from 2 is where Langmuir's descent
    corrections and Tobler's fast descents part from the rules that add
    time for every metre down (8–20 % down).
-   **Colours** (checked with the dataviz skill's validator): the line is
    one blue ramp, ordinal and wider where the methods are further apart
    (3, 4.5, 6 px), light on a light map (`#519ced`, `#1b64be`,
    `#0e3d7e`) and its own steps on a dark one (`#338ced`, `#84b9f3`,
    `#cce3fd`). The offline basemap is always the light one, so the ramp
    follows the map's background, not the page's theme. The chart's three
    method lines take the first three categorical slots, which pass the
    all-pairs checks in both themes; the recorded line wears the text
    colour; DIN 33466 is the dashed zero line. Five sets of hour marks
    would not stay apart in colour, so the map marks one method at a time
    (estimated, violet) and the recorded hours (green), each labelled
    "1 h", "2 h".
-   **Twins:** the table of each method's moving time, difference to
    DIN 33466 and full hours, and the per-kilometre table; the command
    line prints the same.

### Replay of a walk (24.4)

The profile bins carry only each bin's elapsed time, so a 20-minute stop
inside a bin would show as the dot crawling through 50 m. The replay has
its own report instead (DATA_MODEL §7.24): the recorded clock sampled
where the walk moved on 25 m or started or stopped moving (ADR-007's
moving steps), so during a stop the clock runs and the dot stays. It
holds times and distances only; the page places the distance on the map
line it already has, and moves the profile's cursor with it.

-   **Motion:** nothing moves before Play; the speeds are ×60, ×300 and
    ×900 recorded seconds per second; with "reduce motion" the replay
    steps once a second by the same amount instead of animating. The
    scrubber and the clock show the same state without playing.
-   **Stops** of 2 min or more (`STOP_MIN_S`) are listed, a recording gap
    apart from a recorded stop; a single step longer than the gap
    threshold has no points and is a gap.
-   **Twin:** the clocks at every kilometre and the stops, under the bar
    and from `alpha replay`.

### Racing walks over a named stretch (24.5)

Two to five walks over a named stretch start together and move by their
moving time from its start, from the times against distance of 24.2
(`moving_s_along`); no new report and no map. Each walk has a lane of
its own along the stretch's length rather than a dot on its elevation
profile: the walks' own parts differ a little, the lanes need no
elevation series, and a dot per lane keeps every walk apart without a
colour per walk (the lanes are labelled). The default field is the
latest walk and the fastest.

-   **Motion:** the replay's player (Play, ×60/×300/×900, a scrubber,
    one step a second with "reduce motion"); nothing moves before Play.
-   **Twin:** the finish table, each walk's moving time over the stretch
    and its gap to the fastest, with its ascent; the clock line names the
    leader and the gap in metres at the scrubber's time.
-   **Easier to read** (UX session 2026-12-19): the walk table shows each
    walk's ascent over its part and says "faster", "slower" or "as usual
    here" with the ratio to the median as the detail; the chart labels
    the median and the usual range, which way is faster, and a marked
    walk in words beside its dot; a walk that passes only the other way
    round is named under "Not included".

### A time slider on the map of all hikes (24.6)

Two sliders over every month from the first dated track to the last
(empty months included, so Play moves on evenly) choose which tracks the
map draws; Play moves the end month on, one month a step, from the start
month. It uses the start dates the track list already has; `GET
/map/tracks` is unchanged. A range that is set leaves out the undated
tracks and says how many.

-   **Motion:** each step is a redraw, never an animation; Play waits for
    a click, and with "reduce motion" steps once a second instead of
    every 0.6 s.
-   **Colour by year:** one hue (the page's sequential blue). On a light
    map older years are lighter, on a dark map darker, so the newest years
    always have the most contrast. Only four steps stay apart on every map
    background (the plain page in both themes and the basemap's land,
    checked with the colour validator for an ordinal ramp): the newest
    three years each have one, the older years share the fourth ("2023
    and earlier"); undated tracks are grey.
-   **Twin:** "Tracks per year", the number and the distance of the
    shown tracks for each year, and the count line with the range.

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
-   **Methods apart by the growth of their time from the start:** simpler,
    and the chart's slopes show it, but DIN 33466's non-additive formula
    makes flat kilometres after a climb look far apart (above).
-   **The replay from the profile bins' elapsed time:** no new report,
    but a stop would show as slow walking through its bin.
-   **The race on the stretch's elevation profile:** shows where the
    climbs are, but the stretch's line keeps only its source's recorded
    elevation, and several dots on one line hide each other where the
    walks are close; the lanes keep them apart and the profile is one
    click away on the source track.
-   **A colour per year for every year:** past four years the steps of
    one hue are too close to tell apart on the basemap, and a hue per year
    would read as categories; the older years share a colour, and the
    slider shows any one year on its own.
-   **Every method's hour marks at once:** five sets of marks in five
    colours fail the colour checks for marks that can lie anywhere; one
    method at a time with the recorded hours stays readable, and the table
    lists all of them.

## Consequences

-   Report format 52: the pacing report gains `along`. Report format 54:
    the methods along one hike (`GET /tracks/{id}/methods-along`, `alpha
    methods-along`). Report format 55: the recorded clock for a replay
    (`GET /tracks/{id}/replay`, `alpha replay`).
-   `PacingParams.window_m` (100–5000 m) is a parameter; only the default
    window has classes.
-   The range is from generated walks only, as ADR-033's and ADR-034's.
    Real walks will show whether it holds.
-   The later steps of Phase 24 follow the rules above; each new report
    names its provenance (`recorded`, `estimated`, `calculated`).
