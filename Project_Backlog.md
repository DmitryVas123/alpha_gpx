# Project Backlog

Updated 2026-12-16 (Phases 21 to 23 scheduled in the roadmap). Ideas that are not scheduled yet, each with why and
what it needs. When an idea is scheduled, it moves to the next phase in
[MVP_ROADMAP.md](MVP_ROADMAP.md) and leaves this list; what was delivered
is in [CHANGELOG.md](CHANGELOG.md).

## Ideas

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

## Dropped (not feasible for now)

- **Weather Along the Route:** the weather archive has a grid of about
  11 km, too coarse to show differences along a hike, and every extra
  point would send more of the route's location to the service. The
  weather per activity (12.3) stays.
- **Training Load Overview:** "intensity" needs heart-rate or power data,
  which ALPHA does not read. The volume part (distance, ascent, time per
  month and year) is already on the Progress page.
