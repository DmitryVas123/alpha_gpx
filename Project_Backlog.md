# Project Backlog

Updated 2026-12-12 (Phase 19 planned). Ideas that are not scheduled yet, each with why and
what it needs. When an idea is scheduled, it moves to the next phase in
[MVP_ROADMAP.md](MVP_ROADMAP.md) and leaves this list; what was delivered
is in [CHANGELOG.md](CHANGELOG.md).

## Ideas

- **FIT courses as plans**
  - **Why:** routes planned in Garmin Connect arrive as FIT course files,
    not GPX.
  - **Needs:** reading the course messages in ALPHA's own FIT reader
    (ADR-041); a real course file to test with.

- **Dataset project (separate repository)**
  - **Why:** ALPHA's speeds, thresholds, and methods are tested on seven
    recorded activities and synthetic hikes; public hikes by many people
    would show how DIN and the other methods do in general, and how many
    routes a personal fit needs (ADR-016, ADR-017).
  - **Candidates (2026-12-12):** the hikr.org collection on Kaggle (about
    12,000 recorded mountain hikes by many people; listed as CC0, but the
    tracks were collected from hikr.org, so the rights need a check) for
    comparing methods across hikers; the HikeAlong log (130 watch-recorded
    GPX with a timestamp per point, CC BY 4.0, one hiker with repeated
    trails) for how a personal fit improves with more routes and for
    repeats on the same line or climb.
  - **Needs:** ALPHA's library interface and methods (Phase 19); each
    collection's licence and timestamps checked before any download;
    attribution where the licence asks for it; other people's tracks kept
    out of every repository and published report except as aggregate
    numbers; the Garmin FIT SDK, if used, only there as an independent
    check of ALPHA's FIT reader (ADR-041 keeps it out of ALPHA).
- **Pace by gradient as a duration method**
  - **Why:** the pacing table (ADR-033) already measures speed per
    gradient band; as a method it would estimate a plan from it.
  - **Needs:** enough moving time per band, validated by route like the
    baseline; best after 19.3 shows how the other methods do.
- **A benchmark summary in ALPHA's docs**
  - **Why:** the explanations could say how DIN did on public hikes.
  - **Needs:** the dataset project's results with sample counts and
    ranges; only aggregate numbers, with the dataset and licence named.

## Dropped (not feasible for now)

- **Weather Along the Route:** the weather archive has a grid of about
  11 km, too coarse to show differences along a hike, and every extra
  point would send more of the route's location to the service. The
  weather per activity (12.3) stays.
- **Training Load Overview:** "intensity" needs heart-rate or power data,
  which ALPHA does not read. The volume part (distance, ascent, time per
  month and year) is already on the Progress page.
