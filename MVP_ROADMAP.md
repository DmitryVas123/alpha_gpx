# ALPHA --- Roadmap and Status

What is done, what is open, and what comes next. Each kind of information
has one place: the detailed record of finished phases is in
[PHASE_HISTORY.md](PHASE_HISTORY.md), what changed in each release in
[CHANGELOG.md](CHANGELOG.md), the reasoning in the
[decision records](docs/adr/README.md), names and formats in
[DATA_MODEL.md](DATA_MODEL.md), and unscheduled ideas in
[Project_Backlog.md](Project_Backlog.md).

## Delivery strategy

-   Build a tested, deterministic analysis core first; add storage,
    interfaces, models, and AI only on top of it, one phase at a time.
-   Phase exit criteria matter more than dates. A phase is done when its
    criteria are met and documented, not when its task list is empty.
-   Infrastructure waits for a measured need (Phase 9).
-   A phase is planned here in full while it is open. When it is done, its
    record moves to PHASE_HISTORY.md and its row below stays.

## Current state (2026-12-18)

| Phase | Status | Delivered | ADRs |
| 0 Foundation | ✅ | Package, tooling, `.gitignore`, architecture tests | 001, 008 |
| 1 GPX reading and quality | ✅ | `Track`, GPX reader (`<trk>`, `<rte>`, encodings), heuristics, quality warnings, `alpha inspect` | 008 |
| 2 Deterministic analysis | ✅ | Distance, ascent, profile bins, time metrics, climb sections, versioned `analyse()`, JSON report, `alpha analyse` | 004, 007, 009, 010 |
| 3 Persistence and comparison | ✅ | SQLite, original files by hash, cached analyses, `import/list/show/edit/delete`, `compare` | 002 |
| 4 Scenario engine | ✅ | DIN 33466 method registry, assumptions with source, ranges, observed times | 005 |
| 5 API and minimal UI | ✅ | FastAPI, error format, request log, local page, `alpha serve` (**MVP complete**) | 011 |
| 6 Terrain enrichment | ✅ | Copernicus GLO-30 and Bavaria DGM1, analysis on DEM elevation, elevation check, drift warning, terrain slope | 012–015 |
| 7 Personal performance baseline | ✅ | `alpha.modelling`: speed multiplier and flat/vertical factors, route-grouped validation, effort annotation, `--personal` scenarios; later: simulation studies, trend checks, extrapolation flags | 016–019, 021, 024 |
| 8 AI explanation layer | ✅ | Template explanations (scenarios, elevation, baseline, comparison, paths); local Ollama model rewording with validation, English and German; CLI, API, page | 020 |
| 9 Offline map view | ✅ | Map with tracks coloured by gradient, linked to the profile, plan vs activity; offline basemap (`alpha get-map`); optional: hillshade | 022, 023 |
| 10 Route section details | ✅ | Path type and surface per climb section from a local OSM extract (`get-osm`, `paths`, `explain paths`); on the page: map coloured by path type or surface, per-climb shares, plan vs activity (`paths A B`) | 025 |
| 11 Page redesign and progress view | ✅ | List + detail page with tabs and addresses, English/German, progress view (speed by date, months, repeated routes, bests), infographics, drag and drop, list editing; `alpha progress` | 026, 027 |
| 12 Activity context | ✅ | Conditions and equipment notes, season, Progress colouring and highlighting, notes in explanations (caveats), archived weather on request (`alpha weather`), context factors with a simulation study | 028–030 |
| 13 Easier data, clearer feedback | ✅ | Folder and export-archive import, likely duplicates, plan suggestions, editing many at once, data check and "what would help", local model status, `alpha backup`, two independent UX reviews | — |
| 14 Planning a hike | ✅ | Timeline per planned route, plan against activity in Compare, routes side by side, printable sheet, plan as GPX with times (`export-plan`) | 031 |
| 15 Repeats, pacing, round trips, and planning | ✅ | Same line by shape (Progress, `alpha progress`); pacing by gradient band and along the way (`alpha pacing`, Overview); walks of one line stretch by stretch (`alpha same-line`, Overview); activities that follow a plan, on its page (`alpha suggest-activities`); Way back of a plan (the same way or another plan), snow or ice as one context note, clock times from a start time, daylight at the start, plan against activity per point, elevation along the way, UX review of the planning views | 032–039 |
| 16 Page fixes, climb performance, FIT import | ✅ | Phone layout (details first, list as a drawer), German labels; the same climb by shape on any activity, every walk up it (`alpha climbs`, Map & profile, Progress); FIT activity files with ALPHA's own reader; UX review of the changed views | 040, 041 |
| 17 Release 0.3.0, data export, trips, activity sheet | ✅ | Release 0.3.0; `alpha export-data` and the ZIP download (tracks, trip days, reports; no coordinates); trips of several days (`alpha trip`, the Trips view, a trip sheet); the activity sheet; three independent UX reviews | 042 |
| 18 German page, carried weight, relief, release 0.4.0 | ✅ | ALPHA's own texts and explanations in German on the German page; the weight carried per activity; shaded relief from the stored elevation tiles; UX review; release 0.4.0 | 043, 044 |
| 19 Library interface, duration methods, release 0.5.0 | ✅ | `alpha.library` for other projects (pinned); Naismith–Langmuir, Tobler and the Swiss rule beside DIN 33466 (`--method`, the Scenarios tab); each method's error on your hikes (`alpha baseline`, Personal speeds); `tracks_de.csv`; one factor sign; release 0.5.0 | 045, 046 |
| 20 Dataset findings, profile stretch, release 0.6.0 | ✅ | Activities with elevation spikes left out of the fits; Tobler refuses bins steeper than 100 %; a stretch of the profile (drag or type, `alpha stretch`); faster line comparison; one module per topic in `report` and the CLI; release 0.6.0 | 047, 048 |
| 21 All hikes on one map | ✅ | The Map view: every hike as lines or a heat map, filtered by kind, year, season, and effort, with "Hide start and end"; a UX session with three reviewers; the offline basemap downloaded from the page | 049, 050 |
| 22 ALPHA for other developers and language models, release 0.7.0 | ✅ | MIT licence; a core install for the library and an `[app]` extra; a library guide whose code runs in the tests and a generated reference; `llms.txt`, `llms-full.txt`, and Markdown pages on the site; release 0.7.0, published on PyPI | 051, 052 |
| 23 Named stretches, release 0.8.0 | ✅ | A stretch of a plan or an activity saved under a name with its own line (schema 10); every walk over it by date with the speed factor against the median and the chance range (`alpha stretch --save`, `alpha stretches`, the Stretches view); release 0.8.0 | 053 |

Release `0.8.0` (CHANGELOG.md) has Phases 0 to 23; `0.7.0` is on PyPI
as `alpha-gpx`, and 0.8.0 is ready for the owner's upload.
Versions: algorithm `0.3.1`, report format `51`, database schema `10`.
The test suite has about 2,450 tests, including architecture rules,
golden outputs, the adversarial explanation set, and the library guide's
examples.

Reference data: two planned routes and seven recorded activities, all in
`data/local/` (none is shared); five activities are normal effort and two
hard; COP30 for all of them and DGM1 for the Bavarian ones
(DATA_MODEL.md §3).

## Next phase

### Phase 24 --- Seeing the walk

Goal: pictures that answer "where did I gain or lose time, and how do the
methods differ along the way", on the page, from values ALPHA already
calculates. The owner's choices (2026-12-26): a profile coloured by pace,
time against distance, the methods along one hike on the map, a replay of
a walk, racing earlier walks over a named stretch, and a time slider on
the map of all hikes; a 3D terrain flyover stays in the backlog.

What exists: profile bins with their moving time (ADR-009); the scenario
timeline, which applies each method to the route up to a point (Phase
14.1); the four methods (ADR-046); the same-line stretches (ADR-034) and
the walks over a named stretch (ADR-053); the local map with a track's
line (ADR-022) and all lines (ADR-049). There is no animation yet.

Rules for every step (ADR-054, written in 24.1 before the first picture):

-   **A static twin:** every animation has a static chart or a table with
    the same values; no number is only in motion.
-   **Motion on request:** nothing moves until the user presses Play; with
    the system's "reduce motion" setting the page steps instead of
    animating.
-   **Labels:** replayed times are *recorded*, method times *estimated*;
    a picture never says which method is "right" or that a route is
    safe, and differences are shown as differences, not verdicts.
-   **Coordinates as today:** only through `GET /tracks/{id}/geometry`
    and `GET /map/tracks`; the new reports carry distances and times only,
    and the privacy test requests every new route.
-   **No new library and no download:** plain SVG and the vendored
    MapLibre; every text through `t()` with its German entry.

Steps:

-   **24.1 The rules and a profile coloured by pace.** ADR-054 (the rules
    above). Each 50 m bin's speed factor (DIN 33466 time of the bin over
    its moving time), smoothed over a window in metres (a parameter: a
    single bin is about a minute of walking and too noisy). The window is
    chosen on generated walks with a known pace and recorded in the ADR,
    like ADR-034's noise floors. The profile's line is coloured by it,
    with a legend and the table of the pacing bands as its twin. Plans
    and walks without moving time get no colour. Report format 52.
-   **24.2 Time against distance.** Distance across, moving time down; a
    steeper line is a slower part. For the walks over a named stretch and
    over the same line (each walk's time at the stretch's 50 m bins, from
    its own profile, scaled to the stretch's length), and for an activity
    linked to a plan: the plan's estimate (faster, baseline, slower) as a
    band and the recorded walk as a line. Twin: the table of times at the
    stretch's kilometres.
-   **24.3 The methods along one hike, on the map.** A new report, no
    coordinates: each method's baseline moving time from the start at
    every 50 m bin (the timeline rule applied at every bin) and, for an
    activity, the recorded moving time. On the map: each method's hour
    marks along the line, and the line coloured by how far the methods
    are apart in each kilometre; under it, a chart of each method's time
    minus DIN 33466 against distance. Plans and activities; the
    difference is labelled estimated, the recorded line recorded.
-   **24.4 Replay of a walk.** A dot moves along the line on the map and
    the profile's cursor with it, by recorded time: Play, Pause, speed
    (×60, ×300, ×900), a scrubber, and the clock. Stops show as the clock
    running while the dot stays. Positions come from the profile bins'
    times and the distances the map already has: no new coordinate route.
    Twin: the profile with its cursor and the times table.
-   **24.5 Racing earlier walks, and named stretches easier to read.** Two
    to five walks over a named stretch start together on its profile (24.2's
    data, no map); the gap to the fastest at the end. With it the UX
    session's asks (2026-12-19): each walk's ascent over the stretch,
    plain words ("faster or slower than usual here") with the factor as a
    detail, the median line and the band labelled in the chart, and the
    walks left out listed with the reason ("Not listed: #16, the other
    direction").
-   **24.6 A time slider on the map of all hikes.** A range of dates to
    show, Play by month, colour by year or season; the counts per year as
    its twin. `GET /map/tracks` already has each line's date.
-   **24.7 UX session and release 0.9.0.** A hiker and an accessibility
    tester (keyboard, screen reader, reduce motion, phone width, German)
    on invented walks; fixes; docs; release 0.9.0 (upload by the owner).

Exit criteria: the four checks, the docs build, and the explanation
evaluation pass; goldens unchanged except `format_version`; ADR-054 holds
the smoothing window with its measurements; no coordinates in the new
reports, CLI output, or logs, and the privacy test covers the new routes;
every animated view has its static twin and does not move before Play or
with "reduce motion" (checked in a headless browser).

Not in this phase: a 3D terrain flyover (terrain tiles from the terrain
models would need a new route and an ADR; in the backlog); exporting an
animation as a video or GIF; replaying several walks on the map at once
(24.5 races them on the profile).

## Planned later

Each is planned here in full when it becomes the next phase.

-   **Phase 25 --- ALPHA as an MCP server: a decision first.** Later, by the
    owner's choice (2026-12-16). A
    read-only, local (stdio) server would let an AI client ask about the
    stored hikes. Before any code, an ADR decides whether ALPHA offers
    it, because it meets three rules: report data reaches whatever model
    the client uses, hosted ones included (today only a local Ollama
    model sees anything); the client's text is not validated against the
    facts (ADR-020) and could break the product boundary (§1 of
    CLAUDE.md); and coordinates must never be exposed. If it goes ahead:
    coordinate-free report JSON only, opt-in, the standard library like
    `alpha.llm`, and a clear warning about hosted clients.

## Open items

### Needs data or the owner's input

-   **Upload 0.8.0 to PyPI (the owner's step).** Tagged `v0.8.0`
    (2026-12-26); build, `twine check`, upload as in README "Releasing".
    The 0.7.0 tokens are best replaced by one scoped to `alpha-gpx`.
-   **Named stretches on real walks.** The 90 % share and the 0.92–1.08
    range (ADR-053) come from generated walks; a stretch saved on a route
    walked several times will show whether junctions and GPS noise behave
    the same.
-   **Pushing from an SSH session (from 20.3):** works from a desktop
    session (2026-12-16). Over SSH, Git Credential Manager cannot store a
    login ("Unable to persist credentials with the
    'wincredman' credential store"). An SSH key for GitHub, or
    `credential.credentialStore dpapi` with a token, would let a push
    work without a desktop login; then README's setup says how.
-   **More normal-effort routes.** Three more activate the flat/vertical
    model (8 routes, ADR-017). Steep normal-effort hikes help most: in
    the simulation two steep routes among 8 did as much for steep
    predictions as 12 more similar routes (ADR-021). If real hiking does
    not follow DIN, steep routes absent from the fit are mispredicted by
    11–19 %; long ones are the only way to see fatigue (ADR-024).
-   **Fatigue term (ADR-024, proposal 3):** only if long normal-effort
    hikes show a length trend in `alpha baseline`. The trend checks and
    extrapolation flags are in place.
-   **Moving threshold for speed fits: checked, unchanged.** On real
    hikes, only 0–5 min of climbing per hike is at 0.15–0.3 m/s; that
    band is mostly rests. Recheck if very steep normal-effort hikes are
    added (ADR-021). At DIN speeds, a slow climber (vertical factor 0.8)
    on a constant 20 % slope moves at about 0.3 m/s in 3D (dataset
    project, generated hikes); the public hikes can show how much real
    climbing is that slow.
-   **One-way routes.** Separate ascent and descent rates need several;
    today they share one factor (ADR-017).
-   **An explicit effort factor** needs about three hard and five normal
    efforts on varied terrain (ADR-018).
-   **Strava reference values** (distance, moving time, gain) for
    activities 3–7. The distance and moving-time rules are calibrated on
    two activities from one device (ADR-007, ADR-010).

### Optional improvements

-   **Page, from the UX reviews (Phase 11 to 18.5):**
    -   On a phone, wide tables scroll sideways inside their box.
-   **Repeats by shape (ADR-032, ADR-034, ADR-040):** thresholds and the
    day-to-day range come from synthetic walks; recheck on real repeats.
-   **FIT files (ADR-041):** checked only on generated files; a real
    watch file (`fit_a` in `data/local/references.json`) runs the
    skipped test.
-   Ollama's GPU backend fails now and then with a CUDA error. ALPHA then
    runs on the CPU, slower (45 s instead of 25 s per explanation), and
    says so. Restarting Ollama usually helps. If it keeps coming back,
    pin an Ollama version or report it upstream.
-   Revisit provisional thresholds as data grows:
    -   drift 20 m (ADR-014);
    -   baseline gates of 5 and 8 routes (ADR-016, ADR-017);
    -   moving speed 0.3 m/s (ADR-007).

### Later (only when a real need appears)

-   Use from a phone or a server: needs login, HTTPS, and backups.
    Deliberately not planned while ALPHA is used on one laptop.
-   Automatic import (Strava API or a watched folder): not wanted for
    now; manual GPX stays.
-   Path type as a fitted scenario factor: only with enough routes on
    varied surfaces, validated like ADR-017.
-   Background processing or PostGIS: only if measured imports or
    queries become slow.
