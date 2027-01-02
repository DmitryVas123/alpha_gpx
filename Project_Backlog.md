# Project Backlog

Updated 2026-12-27 (the UX session of Phase 24.7). Ideas that are not scheduled yet, each with why and
what it needs. When an idea is scheduled, it moves to the next phase in
[MVP_ROADMAP.md](MVP_ROADMAP.md) and leaves this list; what was delivered
is in [CHANGELOG.md](CHANGELOG.md).

## Ideas

- **A 3D terrain flyover**
  - **Why:** the track draped over the terrain in MapLibre's 3D view, a
    picture of the whole route at once.
  - **Needs:** terrain tiles from the terrain models ALPHA stores
    (`alpha.dem`), served by a new route, and an ADR; only after Phase 24
    shows which pictures are used.
- **Named stretches in the library (UX session, 2026-12-19)**
  - **Why:** the developer wanted "my times up to the hut over the years"
    from Python; the passes and their measure are pure domain functions.
  - **Needs:** a decision on the names to pin (`passes_over`,
    `measure_pass`, `stretch` of ADR-048) and a guide section, as ADR-045.
- **Wording and space (UX session, 2026-12-19)**
  - **Why:** developer words on the command line ("params", "DEM",
    "bins"), error texts in mixed case and math notation ("0 <= from < to
    <= 9.015 km"), banners that take a phone screen, and "#N" for both a
    track and a stretch.
  - **Needs:** one pass over the CLI and page texts with their German
    entries; `llms-full.txt` without the repository's own instructions.
- **Pictures, second pass (UX session, 2026-12-27)**
  - **Why:** left from the hiker's and the accessibility tester's reports
    (Phase 24.7): values that differ by one between the page and the
    command line (the page rounds the report's already rounded values),
    line colours under 3:1 on white (two method colours, the lightest
    year and spread steps; each has a table beside it), the "slower" orange
    next to the gradient bands' ochre, chart text of about 10 px on a
    phone and the methods chart without end labels there, legends without
    line widths, the replay bar below the map's note and legend, stops in
    the replay's table that cannot be clicked, unlabelled earlier walks in
    a stretch's time chart, the plan's difference to DIN in its own
    column, and full hours by the watch's clock as well as by moving time.
  - **Needs:** each a small change with its German entry; the colours a
    decision against ADR-054's validator results.
- **Page fixes from the second UX session (2026-12-27)**
  - **Why:** from the visual reviewer and both hikers (Phase 24.7):
    - the trip day table is wider than its card at every width, and its
      day-2 warning stretches the route column;
    - hidden screen-reader text (`.sr-only` without `top`/`left` or a
      positioned parent) widens pages to 1577 px and adds second
      scrollbars;
    - the page does not notice tracks imported on the command line until
      a reload ("Track #6 not found");
    - "Colour by path type / surface" without OpenStreetMap data quietly
      shows gradient;
    - a plan without elevation shows an empty "Distance by gradient", a
      header over "none", and "unknown – unknown"; "unknown" is written
      five ways;
    - end labels collide in Compare's "Time against distance" and hour
      labels on the methods map; chart text size varies from 7 to 22 px;
    - the header takes two rows on a desktop and five on a phone; h4 looks
      stronger than h3; range sliders use the browser's blue; map controls
      stay white in the dark theme; dates break in the middle;
    - tracks cannot be renamed (an unnamed FIT file stays "(unnamed)"); the
      data export leaves out named stretches; `alpha backup` does not say
      where the backup went.
  - **Needs:** small changes each, with their German entries and a browser
    check at 1280, 768, and 390 px in both themes; renaming a track needs
    an edit field and `alpha edit --name`.
- **Decisions left from the second UX session (2026-12-27)**
  - **Fit routes by same line:** personal speeds group activities by their
    linked plan (ADR-016, kept in ADR-032), so two unlinked walks of one
    route count as two routes ("3 of 5 routes" next to "Same line: 1"),
    and validation sees one route twice. Grouping by same line would need
    a new ADR and a measurement on the dataset project.
  - **Terrain-model tile names in reports:** the elevation provenance
    lists the tiles used, which give a track's place to about 0.25°.
    Dropping them, or keeping them only in the database, is a privacy
    decision (ADR-012, ADR-022).
  - **A token for `alpha serve`** beyond this computer (ADR-055 "Not
    chosen"), and `alpha import --json` with the new track IDs, `--kind`
    and `--effort` at import, for scripts.
  - **Library:** a start time on `TrackSummary` (plans have none, so
    `time_utc_s[0]` is NaN); `method_reference_times` raises when one
    method refuses a walk (now only a real bin steeper than 100 %), so the
    guide's "Comparing the methods" example stops there; a point with a
    non-numeric coordinate rejects the whole file although the guide says
    such points are excluded.
- **Library extras (UX session, 2026-12-19)**
  - **Why:** asked for: the fitted range as scenarios (`speed_multipliers`
    from `single_interval`), a filter example for activity types and
    synthetic data, the JSON report builder, a value without flagged GPS
    jumps, and `Track` checking its enum fields.
  - **Needs:** each its own small decision; none blocks using the library.

- **FIT courses as plans**
  - **Why:** routes planned in Garmin Connect arrive as FIT course files,
    not GPX.
  - **Needs:** reading the course messages in ALPHA's own FIT reader
    (ADR-041); a real course file to test with.

- **Dataset project: started 2026-12-14, a separate repository**
  ([alpha_dataset](https://github.com/DmitryVas123/alpha_dataset)). It
  uses ALPHA through `alpha.library` and publishes aggregate reports only;
  its `PLAN.md` holds the plan and results. hikr.org was rejected (rights
  kept by its users). What it found that changes ALPHA becomes an ALPHA
  phase with its own ADR (20.1, ADR-047).
- **Pace by gradient as a duration method**
  - **Why:** the pacing table (ADR-033) already measures speed per
    gradient band; as a method it would estimate a plan from it.
  - **Needs:** enough moving time per band, validated by route like the
    baseline; best after 19.3 shows how the other methods do.
- **A benchmark summary in ALPHA's docs**
  - **Why:** the explanations could say how DIN did on public hikes.
  - **Needs:** the dataset project's summary
    (`reports/benchmark_summary.md` there) after it pins 0.6.0; only
    aggregate numbers, with the dataset and licence named. One hiker
    only, so every sentence says so.
- **Explanations for the other duration methods**
  - **Why:** the templates explain DIN 33466 results and the baseline;
    Naismith–Langmuir, Tobler, the Swiss rule, and the method comparison
    (19.3) have tables but no sentences.
  - **Needs:** templates with their German entries, validator tests, and
    attacks in `tests/explain_attacks.py` (CLAUDE.md §7).

- **Campbell et al. (2019) as a duration method**
  - **Why:** on the dataset project's rolling public hikes its 10th
    percentile hiking curve is about unbiased as published (+0.2 % median
    on clean recorded tracks, against +39 % for DIN 33466), and its slope
    limit of ±30° keeps elevation spikes from multiplying the time
    (dataset report `hikealong_experiment_munter_campbell.md`, 2026-12-17).
  - **Needs:** real steep recordings first. On steep climbs it and DIN
    disagree by a factor of about 2.6 (4 km, +1000 m: 89 against 230
    min), and generated hikes cannot say which is right. Munter's rule
    was tested too and is not proposed (it duplicates the Swiss rule).
- **Terrain-model ascent on rolling trails**
  - **Why:** on the same public hikes, COP30 elevation makes every
    duration method 10 to 20 points slower than the recorded elevation
    (DIN +62 % instead of +39 %), so the terrain model gives clearly more
    ascent there. Part may be forest and buildings in a surface model,
    which ALPHA's elevation check already mentions.
  - **Needs:** a comparison of recorded and COP30 ascent per track in the
    dataset project, then a check of ALPHA's DEM smoothing (ADR-012) on
    rolling, forested trails; an ADR only if the smoothing changes.

## Dropped (not feasible for now)

- **Weather Along the Route:** the weather archive has a grid of about
  11 km, too coarse to show differences along a hike, and every extra
  point would send more of the route's location to the service. The
  weather per activity (12.3) stays.
- **Training Load Overview:** "intensity" needs heart-rate or power data,
  which ALPHA does not read. The volume part (distance, ascent, time per
  month and year) is already on the Progress page.
