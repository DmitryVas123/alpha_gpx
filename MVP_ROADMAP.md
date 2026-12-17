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

## Current state (2026-12-16)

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

Release `0.6.0` (CHANGELOG.md) has Phases 0 to 20; Phase 21 is on
master, unreleased.
Versions: algorithm `0.3.0`, report format `50`, database schema `9`.
The test suite has about 2,310 tests, including architecture rules,
golden outputs, and the adversarial explanation set.

Reference data: two planned routes and seven recorded activities, all in
`data/local/` (none is shared); five activities are normal effort and two
hard; COP30 for all of them and DGM1 for the Bavarian ones
(DATA_MODEL.md §3).

## Next phase: Phase 22 --- ALPHA for other developers and for language models

Goal: another developer can install the library alone, may reuse it, and
finds a guide and a reference with tested examples; language models,
whether an AI search engine or a developer's coding assistant, find
accurate facts about what ALPHA is, does, and is not. The owner's
choices (2026-12-16): the MIT licence; a core install with an `[app]`
extra; PyPI prepared but uploaded later by the owner; `llms.txt`, clear
facts for AI search, and a reference for coding assistants.

-   **22.1 Licence and package metadata.** `LICENSE` (MIT, the owner as
    copyright holder); in `pyproject.toml` the licence, authors (name
    only), keywords, classifiers, and project links (docs site, source,
    changelog, issues); a licence section in the README. The vendored map
    assets keep their own licences (`api/static/vendor/NOTICE.md`).
-   **22.2 A core install and an `[app]` extra (ADR-051).** `pip install
    alpha-gpx` gives the library (NumPy, pyproj, gpxpy); `pip install
    "alpha-gpx[app]"` adds the CLI, the page, storage, terrain models,
    the basemap, and OSM paths (SQLAlchemy, FastAPI, uvicorn, rasterio,
    pmtiles, osmium). `alpha` without the extra says what to install
    instead of a traceback. CI and the README install `.[app,dev]`. A
    test runs `alpha.library` in a fresh interpreter and checks that no
    `[app]` package was imported; a clean virtual environment with the
    core install runs the guide's example.
-   **22.3 Library guide and reference.** A "Library" page on the docs
    site: install, a first analysis, reading GPX and FIT, the analysis
    and its labels and units, duration methods, fitting validated by
    route, route groups, method comparison, errors, and what is stable
    (`__all__` pinned by `tests/integration/test_library.py`; a change is
    a CHANGELOG line; `ALGORITHM_VERSION` marks changed outputs). Its
    code blocks run in a test on the synthetic fixtures. A reference
    page generated from the signatures and docstrings of every public
    name (standard library `inspect`, no new dependency); a test fails
    when a public name has no docstring.
-   **22.4 Facts for language models (ADR-052).** The docs build writes
    `llms.txt` (the llmstxt.org format: what ALPHA is, then links to
    the pages as Markdown) and `llms-full.txt` (README, the library
    guide and reference, the glossary) to the site root, and a Markdown
    copy of each page beside its HTML. The README opens with what ALPHA
    is, for whom, and what it is not (CLAUDE.md §1). Suggested GitHub
    topics for the owner to set. A test checks that the files are built,
    that their links resolve, and that they hold no personal data
    (neutral labels only, CLAUDE.md §8).
-   **22.5 Release 0.7.0, ready for PyPI.** Phases 21 and 22. The wheel
    and sdist are built and checked; the wheel installs in a clean
    environment, core and `[app]`; the upgrade rehearsal on a 0.6.0
    database; the upload command written down for the owner, who runs it
    when ready (the name `alpha-gpx` was free on 2026-12-16). Tag after
    the owner's merge.

Exit criteria: the four checks, the docs build, and the explanation
evaluation pass; goldens unchanged; the library runs from a core install
in a clean environment; the guide's examples run in the tests; `llms.txt`
and `llms-full.txt` are on the built site.

Not in this phase: the upload to PyPI (the owner's step); an MCP server
(Phase 24); renaming the package or the `alpha` command; new library
functions.

## Planned after Phase 22

Each is planned here in full when it becomes the next phase.

-   **Phase 23 --- Named stretches.** A stretch from 20.2 saved with a
    name ("the climb to the hut") and every walk over it compared: time,
    speed, ascent per hour, by date, with the day-to-day range of the
    same-line comparison (ADR-034, ADR-040). Needs a table (schema 10)
    and the matching of a walk to a saved stretch by shape.
-   **Phase 24 --- ALPHA as an MCP server: a decision first.** Later, by the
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
