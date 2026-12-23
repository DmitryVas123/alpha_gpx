# Project Backlog

Updated 2026-12-16 (Phases 21 to 23 scheduled in the roadmap). Ideas that are not scheduled yet, each with why and
what it needs. When an idea is scheduled, it moves to the next phase in
[MVP_ROADMAP.md](MVP_ROADMAP.md) and leaves this list; what was delivered
is in [CHANGELOG.md](CHANGELOG.md).

## Ideas

- **Named stretches easier to read (UX session, 2026-12-19)**
  - **Why:** the hiker read "0.84 (beyond chance)" on the fastest walk as
    "slow that day"; the table shows no ascent per walk, so a walk that
    climbed less is not visible as such, and walks left out (the other
    direction) are mentioned only in a note.
  - **Needs:** each walk's ascent over the stretch; plain words ("faster
    or slower than usual here") with the factor as a detail; the median
    line and the band labelled in the chart; "Not listed: #16 (other
    direction)". On real walks first (the open item on real walks).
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
