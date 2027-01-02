# Changelog

Versions of the `alpha-gpx` package. The algorithm, report format, and
database schema have their own versions (DATA_MODEL.md); they are listed
with each release.

## Unreleased

Nothing yet.

## 0.9.0 --- 2027-01-02

Phase 24: seeing the walk. 0.8.0 was tagged but not uploaded to PyPI; this
release contains it, so an upgrade from 0.7.0 also brings the changes
listed under 0.8.0.

-   **The rules for every picture** (ADR-054): a static twin for every
    animation, motion only on Play and never with "reduce motion",
    recorded and estimated values labelled, coordinates only through the
    map routes, no new library.
-   **Pace along the way** (24.1): the profile on Map & profile is
    coloured by where an activity was slower or faster for its terrain
    than on the rest of the hike (the speed factor over 250 m around each
    50 m, against the hike's own; usual 0.94–1.05, measured on generated
    walks with `scripts/eval_pace_along.py`). The Overview tab and `alpha
    pacing` list the slower and faster stretches. Report format `52`: the
    pacing report gains `along`.
-   **Time against distance** (24.2): distance across, moving time down,
    for every walk over a named stretch (the latest highlighted), the walks
    of the same line the same way round, and a plan's estimate (baseline
    and faster–slower range) against the activity that followed it. Each
    chart has a table of the same times beside it, a crosshair with the
    times at the cursor, and colours checked for colour vision
    deficiency; charts on a track's page now take the width of the
    details beside the list. Report format `53`.
-   **The duration methods along one hike** (24.3): `alpha methods-along
    ID` and `GET /tracks/{id}/methods-along` give each published method's
    moving time from the start at every 50 m, its full hours, and, for an
    activity, the recorded moving time. On Map & profile, "Colour the
    track by: how far the duration methods are apart" colours each
    kilometre by the slowest method's time over the fastest's (close
    below 1.5, far from 2) and marks one method's full hours and the
    recorded ones; under the profile, each method's time minus DIN 33466
    against distance, with tables of the same values. Report format `54`.
-   **Replay of a walk** (24.4): on Map & profile, "Replay of the walk"
    moves a dot along the map line and the profile's cursor by the
    recorded clock: Play and Pause, ×60, ×300 or ×900, a scrubber, and the
    time since the start, the moving time, and "not moving" during a stop,
    where the clock runs and the dot stays. Nothing moves before Play;
    with "reduce motion" it steps once a second. `alpha replay ID` and
    `GET /tracks/{id}/replay` give the clocks at every kilometre and the
    stops of 2 min or more. Report format `55`.
-   **Racing your walks** (24.5): on a named stretch's page, two to five
    walks start together and move along the stretch in lanes by their
    moving time, with the same player; the table under it gives each
    walk's moving time over the stretch and its gap to the fastest.
-   **Named stretches easier to read** (24.5, from the UX session): each
    walk's ascent over its part, "faster than usual here", "slower than
    usual here" or "as usual here" with the ratio to the median as the
    detail (also in `alpha stretches show`), the median and the usual
    range labelled in the chart with which way is faster, and a walk over
    the stretch the other way round named under "Not included" ("walked
    the other way") instead of left out silently.
-   **A time slider on the map of all hikes** (24.6): "From" and "To"
    choose a range of months, and "Play by month" moves the end month on
    so the hikes appear in the order they were walked (one month a second
    with "reduce motion"). "Colour: by year" colours the newest three
    years in steps of one blue and the older ones together. "Tracks per
    year" lists the number and distance of the shown tracks for each year.
-   **From the UX session** (24.7, a hiker and an accessibility tester on
    invented walks):
    -   pace along the way no longer prints the hike's own factor beside
        the parts' factors (it adds DIN 33466 time per 50 m, the parts per
        part, so the two differ); a note says so, and that the way around
        a stop can show as faster;
    -   sliders and scrubbers tell screen readers the month or the clock,
        not a number; the replay steps a minute and the race ten seconds
        per arrow key; Pause and the end are said once, and the count line
        is quiet while the map plays month by month;
    -   the race keeps every walk's box usable and says why a change is
        refused, writes its times in one format, says "At the start" and
        marks the leader; the replay's marker waits at the start;
    -   German: „Nicht enthalten“, „hier langsamer als üblich“, a stop is
        a „Rast“, „Abschnitt anzeigen“, full hours separated by " · ";
    -   the speed select is named by its visible label; a dashed line is
        dashed in its legend; the methods legend says "the slowest … times
        the fastest"; the compare summary speaks of "the values both
        tracks have"; dates do not break in the stretch table on a phone.
    -   The server-text test no longer lets the explanations' catch-all
        template hide a missing German entry.
-   **From the second UX session** (24.7, two hikers, two developers, and
    a visual reviewer on invented walks in an invented valley). Algorithm
    `0.3.2`, report format `56`; the golden outputs differ only in
    `algorithm_version` and `format_version`.
    -   **Wrong numbers fixed:**
        -   the duration methods' profile steps no longer turn the small
            dips inside a mostly uphill walk into cliffs (Tobler refused
            such a walk, and every method's hour marks moved; ADR-046);
        -   "Walks of this line" counts only what a walk was matched to:
            a walk that only went up no longer "covers" the way down of an
            out-and-back, with times "beyond chance" there;
        -   "Same climb" compares every walk on the first walk's climb at
            its own pace (its speed factor), as two sections of one climb
            can start or end apart;
        -   a walk's recording gaps (a paused watch) show in "Where the
            time went" and as a tile on the Overview;
        -   "Check data" says that a GPS jump's distance stays in the
            distance, and the Scenarios tab names the efforts personal
            speeds use as Personal speeds does. GPS jumps stay in the
            fits: leaving them out did not lower the error (ADR-047).
    -   **The local API answers only this computer** (ADR-055): requests
        that name another host get 400 `HOST_NOT_ALLOWED` (a page using
        DNS rebinding), changes from another site's page 403
        `ORIGIN_NOT_ALLOWED`. The terrain-model error no longer names the
        tile, which gave the track's place.
    -   **Command line for scripts** (DATA_MODEL.md §6.3): errors go to
        stderr, with `--json` as one JSON line; `export-data` and
        `export-plan` no longer accept a `--json` they ignored; a data
        folder that does not exist is an error, not a new empty library;
        `alpha --version` names the package, algorithm, report format, and
        schema versions; the exit codes are documented. The stored track
        report gains `format_version`.
    -   **Library:** `ClimbSection`, `Direction`, `ElevationSource`,
        `Inference`, `ProfileBin`, and `QualityWarning` are exported from
        `alpha.library`; `read_file` given a path says that it takes bytes;
        an XML file that is not GPX is refused with `INVALID_GPX` instead
        of reading as no tracks; `llms.txt` names the facts scripts get
        wrong most often and links `llms-full.txt`.
-   **The page no longer scrolls as a whole** beside the list and the
    details on Map & profile and named stretches: the player's hidden
    status for screen readers sat below the window and made the page
    taller; the scrolling areas now hold what is positioned inside them.

## 0.8.0 --- 2026-12-18

Phase 23: named stretches. A stretch of a plan or an activity saved under
a name, and every walk over it compared by date, on the command line and
on the page, and the fixes from a UX session with a hiker and a developer.
Algorithm `0.3.1` (from `0.3.0`: a track of one point has unknown ascent,
descent, 3D distance, and times instead of zero; the golden outputs differ
only in `algorithm_version` and `format_version`), report format `51`
(from `50`: named stretches and every walk over one; see DATA_MODEL.md),
database schema `10` (from `9`: two new tables; a 0.7.0 database is
upgraded on first use, after a backup, and was rehearsed).
`alpha.library` gains eight names (below); the others are unchanged.
**Upgrading:** `pip install --upgrade "alpha-gpx[app]"`; the first command
upgrades the database and keeps a copy in `backups/`.

-   **Walks over a named stretch (Phase 23.1, ADR-053):** the domain finds
    every pass of a walk over a saved stretch's line: the start, then the
    end within 100 m, and the piece between following the line by 90 %
    both ways in the saved direction; a lap counts twice. "Beyond chance"
    is a speed factor outside 0.92-1.08 of the stretch's median. Measured on
    generated walks with `scripts/eval_named_stretch.py`: no false pass
    and no missed pass over five seeds. Nothing is stored or shown yet
    (23.2 to 23.4).
-   **Named stretches stored (Phase 23.2, schema 10):** a stretch of a plan
    or an activity is saved under a name with a line of its own (two new
    tables), so it outlives the track it was cut from. The upgrade from
    schema 9 only adds the tables and runs after a backup. Rehearsed on a
    0.7.0 database of invented hikes with a plan and its way back, efforts,
    conditions, a carried weight, a plan link, and a trip: twelve commands
    print the same in 0.7.0 and after the upgrade, and `export-data` writes
    the same files. Not yet on the command line or the page (23.3, 23.4).
-   **Every walk over a named stretch (Phase 23.3, report format 51):**
    `alpha stretch ID --from-km A --to-km B --save NAME` keeps a stretch;
    `alpha stretches list`, `show N` (every walk over it by date: moving and
    elapsed time, speed, ascent per hour, the speed factor against DIN
    33466, its ratio to the median, and "beyond chance"), `rename N NAME`,
    and `delete N --yes`. Each walk is measured over its own part, its ends
    snapped to whole 50 m bins. The golden outputs changed only in
    `format_version` (`50` to `51`).
-   **Named stretches on the page (Phase 23.4):** "Save as named stretch"
    under a stretch on a track's profile, and "Stretches" in the top bar:
    the list, and for each stretch every walk over it in a table and a
    chart of the speed factor with the day-to-day range shaded. API:
    `GET`/`POST /stretches`, `GET`/`PATCH`/`DELETE /stretches/{id}`.
-   **UX session (Phase 23.5):** a hiker (command line and page, English
    and German, phone width) and a developer (the library from a clean
    `pip install`, its guide and `llms.txt` only) tested 0.8.0 on invented
    walks: 48 findings, none blocking. Fixed:
    -   *Library guide:* the personal-speeds example failed with a
        `KeyError` when a walk had no other walk on its line
        (`route_groups` leaves it in no group, now said in its docstring);
        the guide now gives it a route of its own, and its test has such a
        walk. The examples say they run in order, check `None` before
        dividing, and pass `mypy --strict`. New: what the breakdown means
        per method, that the methods other than DIN 33466 do not use the
        speeds in their `assumptions`, string enums, and which features
        are only in the app (also in `llms.txt`).
    -   *`alpha.library`:* exports `FitStatus`, `HeightParams`,
        `QualityParams`, `ReadErrorCode`, `ScenarioInputError`,
        `ScenarioMethod`, `TrackKind`, and `WarningCode`, which signatures
        and results use; the reference keeps whole first paragraphs.
    -   *Analysis:* a one-point track no longer gives ascent and descent of
        0 m (and so a 0 h estimate); they are unknown. A method refused for
        missing elevation names itself, not DIN 33466.
    -   *Named stretches:* a walk's pass ended up to 100 m early when GPS
        noise put a point just outside the 100 m reach of the end (the
        source walk of a stretch saved at 1.00-3.60 km was listed at
        1.00-3.50 km); each end is now the nearest point while the walk is
        close (ADR-053, the evaluation unchanged). A deleted stretch's
        number is not given again. On a phone the chart and the profile
        keep readable labels and the table shows the speed factor first;
        the German page no longer translates a word inside a stretch's
        name.
    -   *Check:* `alpha check` and the page say what is missing (no effort,
        or no condition or equipment); the example command no longer sets
        `--effort normal` on activities that have an effort (it would have
        reset walks marked hard). New report fields `without_effort_ids`
        and `without_notes_ids`.
    -   *Smaller:* an import says when a track has fewer than 2 points; the
        page says when it shortens a km range to the track's end; the
        duplicate hint under Personal speeds no longer claims the walk is
        fitted twice; "DEM" and "NAME" are apart in `alpha list`; `compare`
        prints its `*` legend only with a mark; "0 m" instead of "-0 m";
        pacing leaves out gradient bands under 5 m.
-   **On PyPI:** `alpha-gpx` 0.7.0 is published
    (https://pypi.org/project/alpha-gpx/; uploaded by the owner on
    2026-12-17, rehearsed on TestPyPI). The README, the library guide, and
    `llms.txt` install with `pip install alpha-gpx` and
    `pip install "alpha-gpx[app]"`.

## 0.7.0 --- 2026-12-17

Phases 21 and 22: every stored hike on one offline map, and ALPHA ready
for other developers (MIT licence, a core install for the library, a
library guide and reference, facts for language models). Algorithm
`0.3.0` (unchanged), report format `50` (from `48`: the lines of all
tracks and the basemap download; see DATA_MODEL.md), database schema `9`
(unchanged: a 0.6.0 database is used as it is). Rehearsed on a 0.6.0
database with a plan and its way back, efforts, conditions, equipment, a
carried weight, a plan link, and a trip: nine commands print the same in
both versions, the same reads leave the same rows, and the same writes
add the same rows. `alpha.library` names and parameters unchanged; eleven
of its names gained docstrings.
**Upgrading:** `pip install "alpha-gpx[app]"` (or `pip install -e
".[app,dev]"` in a checkout) for the command line and the page; without
the extra, `alpha` says what to install.

-   **Release (22.5):** version `0.7.0`, ready for PyPI: the wheel and
    sdist pass `twine check --strict`, the README (the package's page on
    PyPI) links by full address, and README "Releasing" has the upload
    commands. The upload itself is the owner's step.
-   **Lines of all tracks (21.1, ADR-049):** `GET /map/tracks?spacing_m=`
    gives every track as points every 25 m along the way (10 to 200 m),
    for the map of all hikes on this computer. Like the geometry of one
    track it is the page's only, never logged, and never printed by the
    CLI. The privacy test now requests every route of the API, not a
    list of 15. Report format `49` (new report). Goldens:
    `format_version` only.
-   **The Map view (21.2):** "Map" in the header shows every stored track
    on the offline map, as lines (coloured by kind, season, or effort) or
    as a heat map that stays readable from one hike to many, filtered by
    kind, year, season, and effort, with "n of N tracks shown". Hovering
    a line names the track; a click opens it on its Map & profile tab.
    "Hide the ends" (off by default, kept like the relief switch) leaves
    out the first and last 500 m of every line, for a picture that does
    not show where hikes start and end. English and German, phone layout.
-   **Facts for language models (22.4, ADR-052):** the documentation site
    has `llms.txt` (what ALPHA is, then every page as Markdown),
    `llms-full.txt` (the README, the library guide and reference, and the
    glossary in one file), and a Markdown copy of each page. The README
    opens with what ALPHA is, for whom, and what it is not.
-   **Library guide and reference (22.3):** a "Library guide" page
    (`LIBRARY.md`) on reading GPX and FIT, the analysis and its units,
    duration methods, personal speeds validated by route, method
    comparison, errors, and what is stable; its code runs in the tests on
    synthetic hikes. A "Library reference" page (`LIBRARY_REFERENCE.md`)
    lists every public name and the types in its results, generated by
    `scripts/library_reference.py`; a test fails when it is stale or a
    public name has no docstring.
-   **New repository name:** `DmitryVas123/alpha_gpx` (was `gpx_model`;
    GitHub redirects the old repository links). The documentation moved to
    https://dmitryvas123.github.io/alpha_gpx/; the package links, the
    README, and the docs site point there.
-   **A core install and an `[app]` extra (22.2, ADR-051):** `pip install
    alpha-gpx` now installs only NumPy, pyproj, and gpxpy, enough for
    `alpha.library`; the command line, the page, storage, terrain models,
    the basemap, and OSM paths need `pip install "alpha-gpx[app]"`.
    `alpha` without the extra names the missing packages and the install
    command instead of failing with a traceback. **Upgrading a checkout:**
    run `pip install -e ".[app,dev]"`.
-   **Licence and package metadata (22.1):** ALPHA is released under the
    MIT licence (`LICENSE`); the package names its licence, author,
    keywords, classifiers, and links to the docs, source, changelog, and
    issues. Links from the docs to other repository files (such as
    `LICENSE`) point to GitHub on the published site.
-   **The offline basemap from the page (21.5, ADR-050):** the Map view's
    "Download the offline map…" does what `alpha get-map --yes` does,
    after a confirmation that names the areas, the hosts, what they
    learn (which tiles, never the tracks), and the 500 MB limit; the map
    is drawn again on the new file. `GET /map/basemap/plan` (counts, no
    network) and `POST /map/basemap`; report format 50. The basemap's
    error messages are translated on the German page.
-   **UX session (21.4):** three independent reviews of the page (a
    first-time laptop user, a German phone user, accessibility and
    keyboard); fixes:
    -   the Map view lists the shown tracks as links under the map
        (focus or hover highlights the line), and its popup names every
        track under the pointer with date, distance, and ascent; a tap,
        or a click where tracks overlap, shows them as links first.
    -   a visible focus ring in both themes and on the map, form field
        borders at 3:1, the current view marked (`aria-current`) and in
        the tab title, "ALPHA" as the page heading, focus moved to the
        new view's heading after a link in a view opened another, the
        legend and pressed buttons kept in forced colours, and the map
        recoloured when the system switches between light and dark.
    -   on a phone (below 800 px) the whole page scrolls, so the header
        moves away; the synthetic-profile banner has a short text, buttons,
        menus, and tabs are about 40 px high, the maps are shorter, and on
        a touch screen one finger scrolls the page while two move the map.
    -   on the Map view planned routes are dashed, the legend lists only
        the colours of the shown tracks, and summer and "not set" are
        darker on light pages. Many lines are drawn lighter. The heat map
        has a legend from fewer to more tracks, a colour ramp that shows a
        single track and suits colour-blind readers (lighter on dark
        pages), no beads when zoomed in, and a neutral highlight.
    -   a profile switch keeps the open view (a view of one track, plan,
        or trip goes to its list); the Map view keeps the lines until a
        track is imported or deleted and returns to where it was after
        Back, says on the map when no track matches the filters (with
        "Show all tracks"), and keeps the Colour menu in place in heat
        mode, disabled.
    -   texts: the Map view's intro names taps as well as clicks; "Hide
        start and end" leaves out 400 to 900 m at each end, a fixed length
        per track, so the gaps do not ring a shared start, and a visible
        note says what it does and that a start shared by many tracks can
        still show; the basemap hint is its own paragraph above the map,
        with the commands as code; a press on the greyed-out Relief button
        says why it is off; German wording ("angezeigt", "Anstrengung nicht
        angegeben").

## 0.6.0 --- 2026-12-16

Phase 20: what the dataset project measured on public hikes, acted on
(activities with elevation spikes stay out of the fits; Tobler refuses
bins steeper than 100 %), a stretch of the profile, and housekeeping.
Algorithm `0.3.0` (unchanged), report format `48` (from `47`: the
stretch report; see DATA_MODEL.md), database schema `9` (unchanged: a
0.5.0 database is used as it is, without an upgrade). Rehearsed on a
0.5.0 database with notes, a carried weight, a plan link, a way back,
and a trip: every stored row is unchanged, and the same commands add the
same rows as 0.5.0. `alpha.library` names and parameters unchanged.

-   **Release (20.3):** version `0.6.0`.
-   **Elevation spikes and steep bins (20.1, ADR-047):** an activity
    whose elevation series has spikes (`ELEVATION_SPIKE_DETECTED`) stays
    out of the personal fits and the method comparison, listed with the
    reason; `BaselineParams.exclude_warnings` sets the codes. Tobler
    (method version 2) refuses profiles with a bin steeper than 100 %
    instead of giving absurd times. Measured by the dataset project on
    the HikeAlong log: with the 25 spiked hikes left out, DIN's error with
    one route left out falls from 15.3 % to 4.4 % and Tobler's from 75.6 %
    to 4.6 %. `alpha.library.sample_from_summary` gains `warnings=`. The
    owner's fits are unchanged. Report format and goldens unchanged.
-   **A stretch of the profile (20.2, ADR-048):** drag across the profile
    on the Map & profile tab, or type from and to in km, and see that
    stretch's distance, ascent and descent, start, end, lowest and
    highest elevation, average and steepest gradient, and for an activity
    its moving time, speed, and ascent per hour, with the warnings inside
    it. The stretch is widened to whole 50 m bins, shaded on the profile,
    and drawn on the map. `alpha stretch ID --from-km --to-km [--json]`,
    `GET /tracks/{id}/stretch`. Report format `48` (new report). Goldens:
    `format_version` only.
-   **Faster line comparison (20.3):** the check whether two lines follow
    each other measures only the pieces near each run of points, with
    the same result. Grouping 131 public hikes by line took about 9
    minutes and now takes 15 s; plan suggestions, repeated routes, and
    the same climb are faster too. No output changes.
-   **Help of `alpha scenarios` (20.3):** `--help` printed the option's
    internals instead of "your own 95 % range" (argparse read `% r` as a
    format code); the test of every command's help now catches a bare
    `%`.
-   **Code layout (20.3):** `alpha.report`, `alpha.cli.render`, and
    `alpha.cli.app` are packages with one module per topic and the same
    public names. No output changes.

## 0.5.0 --- 2026-12-12

Phase 19: ALPHA as a library for other projects, three more published
duration methods beside DIN 33466, and how each of them fits your
hikes. Algorithm `0.3.0` (unchanged), report format `47` (from `44`:
`method.label` and `method.description` in scenario reports, the
baseline report's `duration_methods`, `tracks_de.csv` in the export; see
DATA_MODEL.md), database schema `9` (unchanged: a 0.4.0 database is used
as it is, without an upgrade). Rehearsed on a 0.4.0 database with notes,
a carried weight, a plan link, a way back, and a trip: every stored row
is unchanged. `alpha.library` is the interface for other projects; its
names and parameters are pinned (ADR-045).

-   **Release (19.5):** version `0.5.0`.
-   **Small items from the reviews (19.4):** the data export also writes
    `tracks_de.csv`, the same rows with semicolons and decimal commas for
    Excel with German settings. Explanations and the page write every
    factor with the multiplication sign (`×1.52`), as the tables do; the
    CLI tables keep `x`. Report format `47` (the manifest lists the new
    file). Goldens: `format_version` only.

-   **Which method fits your hikes (19.3, ADR-046):** `alpha baseline`
    and Personal speeds show, for the activities of the personal fit,
    each duration method's error as published and with a personal factor
    validated by leaving one route out. Below 5 routes nothing is
    validated and no method is named; within 1 point, methods count as
    equal. `alpha.library` gains `compare_methods`,
    `method_reference_times`, `method_inputs`, `MethodSample`,
    `MethodComparison` and `ScenarioInputs`. Report format `46`
    (`duration_methods` in the baseline report). Goldens:
    `format_version` only.

-   **More duration methods (19.2, ADR-046):** Naismith's rule with
    Langmuir's descent corrections and Tobler's hiking function (both
    along the 50 m profile), and the Swiss hiking trails rule of thumb,
    beside DIN 33466: `alpha scenarios --method`, `?method=` on
    `/tracks/{id}/scenarios`, and a "Method" choice on the Scenarios tab.
    They use their own published speeds; typed or personal speeds are
    refused for them. The timeline, height bands, and observed speed
    factors follow the chosen method; DIN stays the default. Report format
    `45` (`method.label`, `method.description`; speeds `null` for the
    other methods). Goldens: `format_version` only.

-   **ALPHA as a library (19.1, ADR-045):** `alpha.library` re-exports
    what another project may call without a database: `read_file` (GPX
    or FIT bytes), `analyse`, `run_scenarios` and the method registry,
    `sample_from_summary`, `fit_speed_multiplier`, `fit_split_speeds`,
    and `route_groups`. A test pins the names and parameters. The fit
    sample checks moved unchanged into `alpha.modelling`. No output
    changes.

## 0.4.0 --- 2026-12-12

Phases 17 and 18: data export, trips of several days, the activity
sheet; the German page in German throughout, the weight you carried,
and shaded relief on the map. Algorithm `0.3.0` (unchanged), report
format `44` (from `39`; added fields and reports, see DATA_MODEL.md for
each version; format `43` adds `template` to every explanation
statement), database schema `9`. A database from 0.3.0 (schema 7) is
upgraded automatically on first use, after a copy in `backups/`
(`alpha-…-before-schema-9.db`); the upgrade only adds the tables
`trips`, `trip_days`, and `track_loads`. Rehearsed on a 0.3.0 database
with notes, a way back, and weather: everything is kept, and the backup
holds the unchanged 0.3.0 data.

-   **Release (18.6):** version `0.4.0`; `alpha trip` prints "1 day"
    instead of "1 days".
-   **UX review of the German page, the weight note and the relief
    (18.5):**
    -   the weight field accepts a decimal comma ("8,5"). Before, a
        browser in English read it as empty and cleared the note; a value
        that is not a number is now refused with a message;
    -   on a phone, the menu wraps instead of widening the page (it made
        phones lay the page out at about 560 px and shrink it, which also
        left the lower part of screenshots blank), and the year cards on
        Progress fit the screen. No page is wider than a 390 px phone now;
    -   the pressed "Relief" button is clearly marked;
    -   German: "Aktivitäten mit deiner Angabe „normal“ (12) hatten …"
        instead of a relative clause before the count.

-   **Shaded relief on the map (18.4, ADR-044):** a "Relief" button on
    every map, off by default, draws the land from the elevation tiles
    already stored (COP30, otherwise DGM1). ALPHA builds terrain-RGB tiles
    locally (`GET /map/relief`, `GET /map/relief/{z}/{x}/{y}.png`; zoom 9
    to 12 for COP30, to 15 for DGM1), caches them in `dem/_relief/`, and
    never downloads for it. Without stored tiles the button is greyed out
    and says why. Measured: 114 COP30 tiles in 6.2 s (median 51 ms), 6.6 MiB
    cache. No report or schema change.

-   **The weight you carried (18.3):** a note per activity in kg, your
    value only (0 to 100; anything else is refused, never clipped):
    `alpha edit ID --carried-kg 8.5` (`none` clears; several IDs at once),
    `PATCH /tracks/{id}` (`carried_kg`, `clear_carried_kg`), and a field
    beside conditions and equipment on the page. Shown in the track list,
    on the overview and the activity sheet, in `tracks.csv`, and as a
    highlight on Progress ("under / … or more" a weight you set, "not
    noted"). No estimate uses it yet. Database schema `9` (new table
    `track_loads`, added after a backup); report format `44`. Goldens:
    `format_version` only.

-   **ALPHA's explanations in German on the German page (18.2, ADR-043
    addendum):** each explanation statement carries the templates it was
    built from (`template`, report format `43`), and the page fills the
    German templates with the same values. Every German draft passes the
    checks a model's German answer must pass (a test on generated hikes;
    `scripts/eval_explain.py --templates` on your reports: 62/62 in both
    languages). Eight attacks on German drafts; the German word list gains
    weather, advice, and certainty words (Regen, Nebel, Gewitter, Umkehren,
    geeignet, Anfänger, immer, …). The swap attack is skipped on a loop with
    equal ascent and descent. Report notes shown as explanation statements
    are translated too. Goldens: `format_version` only.

-   **ALPHA's own texts in German on the German page (18.1, ADR-043):**
    warnings, report notes and reasons, `alpha check` findings, file read
    errors, and API error messages are built by `msg()` from templates
    that are the page dictionary's keys; the page recognises a template,
    shows the German text with the same values (numbers in German format),
    and keeps English for anything it does not know. Replaces the
    hand-written patterns of `notes.js`. A source scan checks every
    template's German entry; a run over generated hikes checks that every
    text of the reports and errors can be translated. Report JSON, goldens,
    export, and CLI unchanged, except the wording of the note on comparing
    two kinds of track and of the XML/GPX read errors.

-   **UX review (17.6), three independent reviews (trips, sheets, export):**
    -   `alpha <command> --help` crashed for every command with analysis
        options (a `%` in a help text); fixed and tested for all commands.
    -   Export: `trips.csv` (one row per trip day); `tracks.csv` columns
        `warning_count`, `values_missing_reason` (were `warnings`, `note`)
        and `recording_gap_s`; `--out` refuses a file and a folder of
        other files, and `--force` replaces an earlier export's reports;
        the link is at the top of Progress and says the file holds your
        names, dates, and notes. Report format `42`.
    -   Trips: the sheet carries every caveat, the synthetic-data label,
        the elevation series, a notes box, and the disclaimer; totals say
        "estimated over n days"; a missing DEM series is a short note
        with a link; "1:56 h faster" instead of a signed time; activities
        by date; focus stays after an edit; errors next to their form;
        removing a day asks first.
    -   Sheets: no heading alone at a page end, no screen link or marker
        on paper, recording gaps shown so elapsed time adds up, the
        estimate range on its own line, "this activity" in the climb
        table; German "Begehung" instead of "Gang".
-   **Activity sheet (17.5):** "Printable sheet" now also on an
    activity: your notes, distance, ascent, elapsed, moving, and stopped
    time, the profile, the climb sections with the other walks up them,
    pacing, the followed plan against what you walked (per point, open
    for paper), and the stored weather. Nothing is looked up or
    calculated for it.
-   **Trips on the page (17.4):** a "Trips" view: create a trip, choose
    each day's planned route and activity, set start times, reorder or
    remove days, and see each day's estimate, end time, sunset, and what
    you walked, with totals; a printable trip sheet with a block per day.
    In German the view is "Mehrtagestouren".
-   **Trips (17.3, ADR-042):** a hike of several days as an ordered list
    of days, each with a planned route, an activity, or both: `alpha trip
    create/add/show/…` and `/trips`. Every day is estimated on its own
    with the same speeds; dates, start and end times, and daylight per
    day; totals; each day's plan beside its activity. Database schema `8`
    (new tables `trips` and `trip_days`, upgraded automatically after a
    backup); report format `41`.
-   **Data export (17.2):** `alpha export-data --out DIR` (or `.zip`) and
    "Download all values" on Progress: one CSV row per track with your
    notes and its values, each track's JSON report, and a manifest with
    the versions; no coordinates or places (report format `40`).

## 0.3.0 --- 2026-12-09

Phases 13 to 16: easier data and clearer feedback, planning a hike,
repeated routes, pacing and round trips, the same climb, and FIT files.
Algorithm `0.3.0` (unchanged), report format `39` (from `24`; mostly added
fields and reports, see DATA_MODEL.md for each version; format `37`
also counts time differences of 15 min or more as material, and `39`
adds the value `fit` to `gpx_element`), database schema `7`. A
database from 0.2.0 (schema 6) is upgraded automatically on first use,
after a copy in `backups/` (`alpha-…-before-schema-7.db`); the upgrade
only adds the table `plan_returns`. Rehearsed on a 0.2.0 database with
notes and weather: tracks, notes, and weather are kept.

-   **UX review (16.5):** the import button says "Import…" and the
    welcome text names FIT; the climb table's columns say "Elapsed" and
    "m/h (elapsed)" (stops included, unlike the walks' moving time); a
    walk beyond chance says so in words; numbers in sideways-scrolling
    tables no longer wrap on a phone.
-   **FIT import (16.4):** FIT activity files from watches are imported
    like GPX (`alpha import`, folders, Strava and Garmin archives, the
    page): position, elevation, and time only; timer pauses split the
    track; damaged files are refused. ALPHA's own reader, no new
    dependency (ADR-041; report format `39`).
-   **Climb performance (16.3):** every walk up the same climb, on any
    activity: moving and elapsed time, m/h, speed factor, and the
    difference to this track's time, marked beyond 0.91–1.10. `alpha
    climbs ID`, `GET /tracks/{id}/climbs`, an "Other walks" column with
    the walks under the climb table, and "Climbs walked more than once"
    on Progress (report format `38`).
-   **The same climb (16.2):** uphill climb sections are matched by shape
    across all activities, whatever route they were part of (ADR-040;
    shown in 16.3). Same-line groups are computed faster, with the same
    results.
-   **Page fixes (16.1):** on a phone, a track's details come first and
    the list opens from "Track list"; screen-reader labels and the map's
    zoom buttons are German on the German page; Compare counts times 15
    min or more apart as a large difference; the walks of a line say where
    a walk began ("started at km 4.5 of this line"), and the Compare map
    marks start (dot) and end (ring); the printable sheet has shorter
    notes (report format `37`).
-   **Planning views reviewed (15.12):** start time, date, breaks, and the
    choice of speeds re-estimate at once on the Scenarios tab; the form
    is in two rows and hides the speed fields with personal speeds;
    fitted rates are rounded; a plan's overview shows one "Times" tile
    linking to the estimates; time cells and Compare's per-point table
    fit a phone; the sheet's GPX links share one row.
-   **Elevation along the way (15.11):** the Scenarios tab ("Elevation
    along the way", folded), the printable sheet, and `alpha scenarios`
    show the distance and estimated moving time in each 500 m height
    band, and the longest climbs without a descent of more than 50 m
    (report format `36`, ADR-039).
-   **Plan against activity per point (15.10):** comparing a plan with an
    activity (`alpha compare`, Compare on the page) now shows, at each
    point of the plan's timeline (tops, bottoms, turnaround, end), the
    estimated moving time beside the recorded moving and elapsed time to
    where the activity passed it, or "not passed" (report format `36`,
    ADR-038).
-   **Daylight (15.9):** with a start time or a date (`alpha scenarios ID
    --start 10:00 --date 2026-12-20`, "Date" on the Scenarios tab and the
    sheet), civil dawn, sunrise, sunset, and civil dusk at the route's
    start, computed offline in this computer's time zone; timeline points
    after sunset are tagged (report format `36`, ADR-037).
-   **Start time (15.8):** a start time (`alpha scenarios ID --start
    10:00`, "Start time" on the Scenarios tab and the printable sheet)
    adds estimated clock times to the timeline and the estimated end;
    breaks are spread in proportion to the moving time. `alpha export-plan
    --start 10:00 [--break-min 45]` names the waypoints with clock times
    (report format `36`, ADR-036).
-   **Snow or ice (15.7):** in the context factors, snow and ice count as
    one note, "snow or ice"; still descriptive and gated (ADR-030).
-   **Way back of a plan (15.5, 15.6):** a one-way planned route can come
    back the same way (`alpha edit ID --return same`) or by another
    planned route (`--return ID`), chosen by you; "Way back" on the page.
    Values, timeline ("turnaround", "back at the start"), estimates,
    Compare, the sheet, the map, and the GPX export cover the whole hike;
    each leg's own values are shown too. A gap between two plans is not
    counted. Database schema `7` (new table `plan_returns`, upgraded
    automatically after a backup), report format `36` (ADR-035).
-   **Phase 15 UX review:** two independent reviewer agents worked
    through the Phase 15 features on demo data (English at 1400 px,
    German at 900 px in dark mode). Changes from their findings:
    -   **Walk comparison:** a speed factor for every walk; the difference
        to this activity in words ("4 min slower") and computed from the
        times as shown; bold when outside the range chance alone gives.
        "0:00 h" instead of "–" for no time outside. The name column stays
        in view while the table scrolls sideways, and stretch headers take
        two short lines. An empty result shows only its message. The
        comparison stays open for a track and has an address
        (`#/track/ID/overview/walks`).
    -   **Pacing:** a line saying whether last against first is within the
        range chance alone gives; readable chart labels and a "×1
        standard" line.
    -   **Plans:** each suggested activity shows its direction. One linked
        to another plan offers "Move link here from #N" and asks first. A
        confirmation follows each link, and the activities linked to the
        plan are listed.
    -   **Progress:** "Linked to the same plan", named by the plan; same-line
        groups named after their first walk, with "Compare these walks".
    -   Notes without internal references, "×" for factors, and German
        wording ("Teil", "Pausenzeit", "Gehzeit").
    -   Report format `35`.
-   **Activities that follow a plan (15.4):** a planned route's page lists
    the stored activities that seem to have followed it, with "Link" for
    each. The command is `alpha suggest-activities PLAN [--json]`, and the
    API is `GET /tracks/{id}/activity-suggestions` (report format `34`).
    It is the reverse of the 13.3 suggestion, with the same 60 % both ways.
    Nothing is linked automatically.
-   **Walks of the same line (15.3):** `alpha same-line ID [--stretches
    N]`, `GET /tracks/{id}/same-line`, and "Walks of this line" on an
    activity's Overview put the activities that follow its line side by
    side. Each walk is aligned to the line bin by bin, the same way or
    the other way round, begun anywhere on a loop. Per stretch it shows
    the moving and not-moving time, how much of the stretch was covered,
    the speed factor for the walk's direction, and for walks the same way
    the difference to this activity. Time off the line counts as outside.
    Descriptive only, with its synthetic noise floor stated (about
    0.90–1.12 per stretch; ADR-034; report format `33`).
    `scripts/eval_line_comparison.py` measures it.
-   **Pacing (15.2):** `alpha pacing ID [--parts N]`, `GET
    /tracks/{id}/pacing`, and an activity's Overview show where the time
    went: moving and not-moving time, speed, and vertical rate per gradient
    band, and the hike in equal parts, each against the DIN 33466 standard
    for its own terrain, with the last part against the first. Descriptive
    only, with its synthetic noise floor stated (about 0.82–1.07; ADR-033).
    The analysis is unchanged (report format `32`).
    `scripts/synthetic_hikes.py --fatigue F` writes hikes with a known
    slowdown; `scripts/eval_pacing.py` measures the ratio against it.
-   **Same line, by shape (15.1):** Progress (`alpha progress`, the page)
    groups activities that follow the same line, linked to a plan or not,
    with the direction of each walk (same way, other way round, unclear).
    Each member follows every other by at least 80 %, which is provisional
    and was checked on synthetic walks (ADR-032). Calculated and
    descriptive: the personal models still group routes by the linked plan
    (report format `31`). `scripts/synthetic_hikes.py --invented
    --variants ...` walks each invented loop several ways.
-   **Plan as GPX with times (14.5):** `alpha export-plan ID --out FILE`
    and the page's download links (Scenarios tab, printable sheet) write
    a planned route with a waypoint at each timeline point, named with
    the estimated moving time ("Top of climb 1, about 2:25 h"), DIN or
    personal speeds. The file contains the route's coordinates; ADR-031
    extends ADR-022 for this export only.
-   **Printable plan sheet (14.4):** a planned route's header links to a
    sheet with the profile, climb sections, path types, estimated moving
    times (DIN and personal, with ranges), the timeline, and space for
    notes, on one printed page (print styles; save as PDF from the
    browser). No new report: the page combines existing endpoints.
-   **Routes side by side (14.3):** `alpha alternatives 1 2 5` and the
    page's "Routes side by side" put two to four routes in one table
    (size, steepness, climbs, estimated time, path types), not ranked
    (report format `30`).
-   **Plan against activity (14.2):** comparing a planned route with an
    activity shows the recorded moving time beside the plan's estimate
    (DIN and personal speeds, with ranges), in Compare and `alpha compare`
    (report format `29`).
-   **Timeline (14.1):** every estimate shows the moving time from the
    start to the top of each climb, the bottom of each descent, the
    highest point, and the end, per scenario (report format `28`).
-   **From the second UX review (13.7):** delete a GPX file from the
    track header (showing its tracks first); likely duplicates named in
    "What would help"; time and m/h per climb section (report format
    `27`); the terrain-model fallback on Compare; plain warning labels and
    German warning texts; ZIPs accepted in the file picker; links in the
    import notice; Reword can be cancelled; compact Edit mode; clearer
    Scenarios and weather wording.
-   **Local model health (13.6):** clearer messages when Ollama's GPU
    backend or model process fails (restart Ollama or the computer);
    `alpha model-status` and "Check local model" on the page show whether
    Ollama runs, the model is installed, and loaded on the GPU.
-   **What to check (13.5):** `alpha check` and the page's "Check data"
    list guessed kinds, likely duplicates, and missing data, with GPS
    recording notes kept apart; "What would help" on Personal speeds says
    how many routes and noted activities each model and note still needs.
    Duplicate detection now also finds duplicates of tracks whose kind was
    edited.
-   **Several at once (13.4):** `alpha edit 3 4 5 --effort normal
    --add-conditions mud` (all tracks checked first; `--add-…` keeps the
    notes each activity has); on the page, tick rows in the list's Edit
    mode and apply an effort and notes; a "not noted yet" list filter.
-   **Suggested plan (13.3):** for an activity without a linked plan, ALPHA
    compares its line with the stored plans and suggests the best match
    (`alpha suggest-plan ID`, the track header's "Link to #N"); nothing
    is linked automatically. Report format `25`.
-   **Export archives (13.2):** `alpha import export.zip` imports the GPX
    files of a Strava or Garmin data export in place (also gzipped and in
    nested ZIPs), with size limits; FIT and TCX files are counted.
-   **Import (13.1):** `alpha import` takes folders (every `*.gpx` inside)
    and ends with one summary; a new activity that starts within 2 minutes
    of a stored one with about the same length is flagged as a likely
    duplicate (CLI, `POST /files` `likely_duplicates`, the page's import
    summary). Nothing is merged or dropped.
-   **Backups:** `alpha backup` copies a profile's database (SQLite online
    backup, also while `alpha serve` runs) and its original GPX files into
    `backups/`; `--all`, `--list`, and `--restore NAME --yes` (the current
    database is copied first). A schema upgrade now copies the database
    before it changes anything.
-   **Page, from an independent UX review** (a reviewer agent on demo
    data, 10 tasks):
    -   a one-line introduction until dismissed; "Observed" in the about
        text;
    -   a missing terrain model for a track offers "use recorded" or the
        Elevation tab instead of an error code; error codes are no longer
        shown;
    -   Compare opens on the latest plan and its activity, with a one-line
        summary; the "large difference" hint only when something is
        flagged;
    -   "saved" after a note; notes in the list rows;
    -   Reword keeps the template visible while the model works;
    -   server notes, scenario names, and the explanation boundary in
        German; a note that ALPHA's own explanations are English;
    -   wording: "normal effort or no effort set", "N routes (needs M)",
        plurals, the minus sign, % on gradient bands, "steepest 50 m",
        weather "hourly values" and "Cancel: nothing is sent", the
        overview's gradient legend, units that do not wrap;
    -   terminal commands for the map, OSM, and DEM with one sentence of
        why and a copy button; no path requests (and no logged errors)
        without OSM data (`/health` reports `osm_data`).

## 0.2.0 --- 2026-12-05

Phase 12, activity context. Algorithm `0.3.0` (unchanged), report format
`24`, database schema `6`. A database from 0.1.0 (schema 4) is upgraded
automatically on first use: the upgrades only add tables (`track_tags`,
`track_weather`); back it up first.

-   **Conditions and equipment** (12.1, ADR-028): the user's notes from
    fixed lists, in `alpha edit`, `PATCH /tracks/{id}`, and as chips on
    the page. Schema 5 adds the `track_tags` table automatically.
-   **Season and highlighting** (12.2): the meteorological season of each
    dated track; Progress colours by effort or season and highlights a
    season, condition, or equipment; Compare and the list show the notes.
-   **Notes in explanations:** the track and comparison explanations name
    the season and notes in a fixed caveat; a model never sees them.
-   **Weather of a past activity** (12.3, ADR-029): `alpha weather ID
    --yes` and "Look up weather…" on the page ask the Open-Meteo archive
    (a location on a 0.1° grid and the dates); schema 6 adds
    `track_weather` automatically.
-   **Context factors** (12.4, ADR-030): pace with / without each note,
    fitted on top of the personal speed factor once a note has 8
    activities on 5 routes (gates from `scripts/simulate_context.py`);
    `synthetic_hikes.py --note` for the `dev` profile.

## 0.1.0 --- 2026-12-04

The first release: Phases 0--11 of [MVP_ROADMAP.md](MVP_ROADMAP.md).
Algorithm `0.3.0`, report format `20`, database schema `4`.

-   **Analysis** (Phases 0--2): GPX tracks and routes, quality warnings,
    distance, ascent, profile bins, time metrics, climb sections, a
    versioned and parameterised `analyse()`.
-   **Storage and comparison** (Phase 3): SQLite, original files by hash,
    cached analyses, `import`, `list`, `show`, `edit`, `delete`,
    `compare`.
-   **Duration scenarios** (Phase 4): DIN 33466 with assumptions that carry
    their source, ranges, and observed times.
-   **API and page** (Phase 5): FastAPI, a local page, `alpha serve`.
-   **Terrain** (Phase 6): Copernicus GLO-30 and Bavaria DGM1, analysis on
    DEM elevation, elevation check, drift warning, terrain slope.
-   **Personal speeds** (Phase 7): a fitted speed multiplier and
    flat/vertical factors, validated by route; effort annotations;
    simulation studies, trend checks, and extrapolation flags.
-   **Explanations** (Phase 8): templates, optionally reworded by a local
    Ollama model and validated against the report; English and German.
-   **Offline map** (Phase 9) and **path type and surface** from
    OpenStreetMap (Phase 10).
-   **Page redesign and progress** (Phase 11): list and details with tabs,
    English and German, a progress view, charts, drag and drop, list
    editing, small profiles in the list, a light/dark switch.
-   **Housekeeping:** the test client uses `httpx2`; dependencies are on
    their current patch versions.
