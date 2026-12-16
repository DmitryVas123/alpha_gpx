# ADR-049: Lines of all tracks for the map of all hikes

-   Status: Accepted
-   Date: 2026-12-16
-   Phase: 21.1

## Context

Activity apps show every walk on one map, as lines or as a heat map, so
a hiker sees where they have been and which paths they walk most. ALPHA
draws one track at a time, or two in a comparison, from `GET
/tracks/{id}/geometry` (ADR-022). That endpoint is the exception to the
rule that coordinates never leave the backend; ADR-031 added the GPX
export of a plan as the second. A map of all hikes needs the lines of
every track at once, so it is a third exception, and it has to be as
small and testable as the first two.

The privacy test of ADR-022 requested a hand-written list of 15
endpoints and searched their responses for the test track's
coordinates. Endpoints added since (stretch, climbs, pacing, same line,
suggestions, alternatives, trips, and others) were never in that list.

## Decision

-   **One endpoint for all tracks:** `GET /map/tracks?spacing_m=` returns
    every track of the profile (report `track_lines_report`, format 49).
    The page filters by kind, year, season, and effort from the track
    list it already has; the endpoint has no filters. No CLI command
    prints it, and it is in no other report, log, export, explanation,
    or prompt.
-   **Even spacing along the way, not Douglas-Peucker:**
    `alpha.domain.geometry.track_lines` resamples each source segment
    every `spacing_m` metres (default 25 m, allowed 10 to 200 m), with
    the first and last point of each source segment. On a heat map every
    metre walked then weighs the same, whatever the recording interval
    (0.6 to 15 m in the reference data). The way is the jitter-filtered
    distance of `distance_min_step_m` (ADR-010), so a long rest adds no
    points and no hot spot. No distances, times, or elevations are sent.
-   **The plain track:** a plan's way back (ADR-036) is not drawn twice.
-   **Five decimals:** about a metre, enough at 10 m spacing or more.
-   **The ends are shown by default:** the page stays on this computer,
    and the lines are the user's own. A switch on the page (Phase 21.2)
    hides the first and last 500 m of every line, for a screenshot that
    does not point to home (since Phase 21.4: 400 to 900 m, a fixed
    length per track, so the gaps do not ring a shared start). Only the
    drawing changes; the server sends whole lines.
-   **The privacy test covers every route:** its list of GET routes comes
    from the app's OpenAPI schema. The three responses with coordinates
    are named with their decision records; every other route is
    requested on a track at distinctive coordinates and must answer 200
    (four named routes cannot answer with data in the test and give their
    409). A new route is checked without being added to the test.

## Alternatives

-   **One request per track to `/geometry`:** no new endpoint, but 131
    requests for 131 hikes, and Douglas-Peucker points that crowd where
    the path bends: a heat map would weigh bends and dense recordings
    more than straight paths.
-   **Douglas-Peucker for lines and even spacing for the heat map:** two
    responses for one view. At 25 m an evenly spaced line is drawn as
    smoothly as needed at the zoom levels that show many hikes.
-   **Filters on the server:** the page has every track's kind, date,
    season, and effort already; filtering there needs no request per
    change and no second copy of the filter rules.
-   **Hiding the ends always, or on the server:** the owner looks at
    their own hikes on their own computer; cutting 500 m off every line
    would hide where most hikes start. A switch leaves it to the moment
    (owner's choice, 2026-12-16).

## Evidence

Measured on 131 invented synthetic hikes (`scripts/synthetic_hikes.py
--invented --count 131 --seed 21`; 6.5 to 17.0 km, median 10.9 km;
0.94 million recorded points), through the API:

| spacing | points | response | gzip | time |
|---|---|---|---|---|
| 10 m | 148,016 | 2.49 MB | 0.63 MB | 1.96 s |
| 25 m | 59,327 | 1.00 MB | 0.26 MB | 1.86 s |
| 50 m | 29,759 | 0.51 MB | 0.14 MB | 1.80 s |
| 100 m | 14,977 | 0.26 MB | 0.07 MB | 1.86 s |

-   The time hardly depends on the spacing: loading the points from the
    database takes 1.67 s, resampling 0.48 s. The page asks once per
    visit to the view.
-   Unit tests: a line recorded every 0.6, 3, or 15 m gives the same
    points; duplicate points and a rest of 40 jittering points add none;
    source segments stay apart; a 1010 m line at 25 m gives 41 regular
    points and the end.

## Consequences

-   Coordinates leave the backend through three responses: the geometry
    of one track, the GPX export of a plan, and the lines of all tracks.
-   Report format 49.
-   If loading ever becomes slow (thousands of hikes), the lines can be
    cached per track and analysis version; not needed at 131.
