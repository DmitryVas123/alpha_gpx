# Architecture decision records

One decision per file: context, decision, evidence, consequences. An ADR
is changed only to record a revision or a new finding (dated in the
text); a reversed decision gets a new ADR that supersedes it.

| ADR | Decision | Phase | Status |
|---|---|---|---|
| [001](001-modular-monolith.md) | Modular monolith; layers introduced when needed | 0 | Accepted |
| [002](002-sqlite-storage.md) | SQLite, original files by SHA-256, cached analyses, additive schema upgrades | 3 | Accepted |
| [004](004-ascent-hysteresis.md) | Ascent and descent by 3 m hysteresis for every elevation source | 2 | Accepted |
| [005](005-scenario-methods-and-assumptions.md) | Scenario methods (formulas) vs assumptions with a source; ML outside the domain | 4 | Accepted |
| [007](007-moving-time-and-stops.md) | Moving time from 3D windowed speed (Strava-calibrated) | 2 | Accepted, rev. 2 |
| [008](008-column-oriented-track.md) | Column-oriented `Track` with NumPy arrays | 0 | Accepted |
| [009](009-profile-bins-and-gradient.md) | 50 m profile bins, unclipped gradient, gradient bands, climb sections | 2 | Accepted |
| [010](010-distance-jitter-filter.md) | Distance with a 3 m minimum-displacement filter | 2 | Accepted |
| [011](011-http-api-and-local-ui.md) | HTTP API, error format, request log, local page; no background workers | 5 | Accepted |
| [012](012-dem-enrichment.md) | DEM enrichment from Copernicus GLO-30 (fixed tiles, 20 m knots, no fallback) | 6 | Accepted |
| [013](013-local-terrain-model.md) | Local terrain model tiles (Bavaria DGM1), metalink downloads | 6 | Accepted |
| [014](014-elevation-drift-check.md) | Drift of recorded elevation against a reference model | 6 | Accepted |
| [015](015-terrain-slope.md) | Terrain slope from the elevation model, separate from track gradient | 6 | Accepted |
| [016](016-personal-speed-baseline.md) | Personal speed multiplier, route-grouped validation, 5-route gate | 7 | Accepted |
| [017](017-flat-and-vertical-factors.md) | Separate flat and vertical speed factors, 8-route gate | 7 | Accepted |
| [018](018-effort-annotation.md) | Effort annotation by the user; baselines fit normal efforts | 7 | Accepted |
| [019](019-personal-assumptions-in-scenarios.md) | Fitted speeds in scenarios, own variation as the range, no fallback | 7 | Accepted |
| [020](020-explanations-and-local-llm.md) | Template explanations; a local model may reword them, validated | 8 | Accepted |
| [021](021-profiles-and-synthetic-data.md) | Local profiles; labelled synthetic hikes; simulation study of the speed models | 7–8 | Accepted |
| [022](022-offline-map-and-track-geometry.md) | Offline map: vendored MapLibre, local basemap file, coordinates for the page only | 9 | Accepted |
| [023](023-basemap-extract.md) | Basemap cut from a Protomaps build with range requests, around the tracks | 9 | Accepted |
| [024](024-misspecification-study.md) | Speed models under misspecification: where they fail (steep extrapolation, fatigue) | 7 | Accepted (findings) |
| [025](025-osm-path-type-and-surface.md) | Path type and surface from a local OpenStreetMap extract, no difficulty tags | 10 | Accepted |
| [026](026-progress-view.md) | Progress over many activities: observed points, a fitted band, no trend claims | 11 | Accepted |
| [027](027-page-modules-and-languages.md) | The page as plain ES modules, English and German texts, no-cache page files | 11 | Accepted |
| [028](028-activity-context-annotations.md) | Conditions and equipment as the user's notes, from fixed lists, in a tag table | 12 | Accepted |
| [029](029-historical-weather-archive.md) | Weather of a past activity from the Open-Meteo archive, on request, location on a 0.1° grid | 12 | Accepted |
| [030](030-context-factors.md) | Context factors from the user's notes, gated by a simulation study (8 activities on 5 routes) | 12 | Accepted |
| [031](031-plan-export-with-times.md) | A planned route as GPX with estimated times as waypoints; coordinates in a file the user asks for | 14 | Accepted |
| [032](032-same-line-groups.md) | Repeated routes by shape: complete linkage at 0.8 both ways, direction, descriptive only | 15 | Accepted |
| [033](033-pacing.md) | Pacing by gradient band and part on moving time; last against first, descriptive, with its synthetic noise floor | 15 | Accepted |
| [034](034-same-line-comparison.md) | Walks of one line side by side: monotone bin-by-bin alignment, equal stretches, coverage, synthetic noise floor | 15 | Accepted |
| [035](035-way-back-of-a-plan.md) | The way back of a planned route: the same way reversed or another plan, chosen by the user; never routed by ALPHA | 15 | Accepted |
| [036](036-clock-times-from-a-start-time.md) | Clock times from a start time; breaks spread in proportion to the moving time | 15 | Accepted |
| [037](037-daylight-at-the-start.md) | Sunrise, sunset, and civil twilight at a plan's start, offline, in this computer's time zone; neutral tags only | 15 | Accepted |
| [038](038-plan-points-on-an-activity.md) | A plan's timeline points found in order along the activity, with estimated and recorded times per point | 15 | Accepted |
| [039](039-elevation-along-the-way.md) | Distance and estimated time per 500 m height band, and the longest climbs without a real descent | 15 | Accepted |
| [040](040-the-same-climb-by-shape.md) | The same climb on different activities: uphill climb sections matched by shape, 0.8 both ways, complete linkage | 16 | Accepted |
| [041](041-fit-activity-files.md) | FIT activity files read by ALPHA's own minimal reader: position, elevation, time; pauses as source segments; damaged files refused | 16 | Accepted |
| [042](042-trips-of-several-days.md) | Trips as an ordered list of days (one plan and/or activity per day); every day estimated alone with the same assumptions; dates and daylight from the first date | 17 | Accepted |
| [043](043-server-texts-in-the-page-language.md) | ALPHA's own texts in the page language: built by `msg()` from a template that is the page dictionary's key; the page recognises the template and fills in the values; reports unchanged | 18 | Accepted |
| [044](044-map-relief-from-stored-dem-tiles.md) | Shaded relief on the map from the stored elevation tiles: terrain-RGB tiles built locally from one dataset (the coarsest stored) on a shared grid, cached, nothing downloaded; off by default | 18 | Accepted |
| [045](045-alpha-as-a-library.md) | ALPHA as a library: one module, `alpha.library`, re-exports reading, analysis, duration methods, and fitting for other projects; names and parameters pinned by a test; no storage or network | 19 | Accepted |
| [046](046-more-duration-methods.md) | Published duration methods beside DIN 33466: Naismith–Langmuir and Tobler along the profile, the Swiss hiking trails rule of thumb; their own speeds (typed or fitted speeds refused), DIN stays the default | 19 | Accepted |
| [047](047-elevation-spikes-in-fits-and-tobler.md) | Activities with elevation spikes stay out of personal fits (with the reason); Tobler refuses profile bins steeper than 100 % | 20 | Accepted |
| [048](048-a-stretch-of-the-profile.md) | A stretch chosen on the profile is widened to whole 50 m bins; ascent and descent by the summary's hysteresis on its points, time from the bins; calculated on the server | 20 | Accepted |
| [049](049-lines-of-all-tracks.md) | Every track as points every 25 m along the way for the map of all hikes, through one local-only endpoint; the page filters and can hide the ends; the privacy test covers every route | 21 | Accepted |
| [050](050-offline-basemap-from-the-page.md) | The offline basemap from the page: a plan without network, then what `alpha get-map --yes` does after a confirmation that names the hosts and what they learn; one download at a time, no coordinates in either response | 21 | Accepted |
| [051](051-core-install-and-app-extra.md) | `pip install alpha-gpx` gives the library (NumPy, pyproj, gpxpy); the command line, page, storage, terrain models, basemap, and OSM paths are the `[app]` extra, and the `alpha` command names it when it is missing | 22 | Accepted |
| [052](052-facts-for-language-models.md) | `llms.txt` and `llms-full.txt` at the site root and a Markdown copy of every page, from the docs build and an MkDocs hook; the README opens with what ALPHA is, for whom, and what it is not | 22 | Accepted |
| [053](053-walks-over-a-named-stretch.md) | A walk passes a named stretch when it passes the start, then the end (100 m), and the piece between follows the line by 90 % both ways in the saved direction; a lap counts twice; "beyond chance" outside 0.92–1.08 of the median DIN factor | 23 | Accepted |
| [054](054-seeing-the-walk.md) | Rules for every picture of Phase 24 (a static twin, motion only on Play, recorded vs estimated, coordinates only through the map routes, no new library); pace along the way: the speed factor over 250 m around each bin against the walk's own, usual 0.94–1.05; the methods along one hike: per kilometre on its own, close below 1.5, far from 2; the replay: its own recorded clock, stops of 2 min or more; the race: lanes along a named stretch by moving time; the time slider: months, colour by year in four steps | 24 | Accepted |
| [055](055-only-this-computer.md) | The local API answers only requests that name this computer (Host check, off on every interface) and changes only from its own page (Origin check); no token | 24 | Accepted |

Numbers not in the table were reserved during planning and never
written:

-   003: GPX as the only input format. This stayed true without needing
    a record.
-   006: background workers. Rejected in ADR-011.

## Writing a new ADR

-   Next free number, file `NNN-short-title.md`.
-   Header lines: **Status**, **Date**, **Code** (modules affected).
-   Sections: Context, Decision, Evidence (measurements, if any),
    Consequences.
-   Add a row to the table above and a line to the `Decisions` section
    of `mkdocs.yml`; `scripts/build_site_docs.py` fails if an ADR is
    missing there.
-   Link the ADR from DATA_MODEL.md when it defines or changes a metric,
    contract, or default.
-   Describe evidence from personal data with neutral labels (Activity A,
    Plan 1); never name hikes, places, or dates.
