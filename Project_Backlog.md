# Project Backlog

Updated 2026-12-12 (dataset project planned). Ideas that are not scheduled yet, each with why and
what it needs. When an idea is scheduled, it moves to the next phase in
[MVP_ROADMAP.md](MVP_ROADMAP.md) and leaves this list; what was delivered
is in [CHANGELOG.md](CHANGELOG.md).

## Ideas

- **FIT courses as plans**
  - **Why:** routes planned in Garmin Connect arrive as FIT course files,
    not GPX.
  - **Needs:** reading the course messages in ALPHA's own FIT reader
    (ADR-041); a real course file to test with.

- **Dataset project (separate repository): planned 2026-12-12**
  - **Why:** ALPHA's speeds, thresholds, and methods are tested on seven
    recorded activities and synthetic hikes; public hikes would show how
    DIN 33466 and the other methods do on other people's walks, and how
    many routes a personal fit needs (ADR-016, ADR-017, ADR-046).
  - **Questions, in order:**
    1. How far is each duration method from real recorded moving times,
       as published and with a personal factor validated by route?
    2. How does a personal fit improve as routes are added: is the gate
       of 5 routes (model 1) and 8 routes (model 2) about right?
    3. Do the same-line and same-climb thresholds (ADR-032, ADR-040),
       measured on generated hikes, also hold on real repeats?
    4. Does the whole chain recover a known pace on generated hikes (the
       check that the benchmark itself works)?
  - **Set-up:** its own repository (`alpha-datasets`, created when work
    starts), Python 3.12, ALPHA installed from the `v0.5.0` tag and used
    only through `alpha.library`. Data in a git-ignored `data/` folder;
    each download is a script run on request, records the source URL,
    date, licence, and SHA-256 of every file, and never runs in tests.
    Generated hikes come from ALPHA's `scripts/synthetic_hikes.py
    --invented` at the same tag (invented loops, no personal paths).
  - **Milestone 1 --- HikeAlong and generated hikes:**
    - **1.1 Check before download:** the licence (CC BY 4.0) and the
      attribution it asks for; that every GPX has a timestamp per point;
      what the CSV/JSON adds (trail name, date). The log is one hiker on
      about six trails, so its results describe one person, not hikers
      in general; every result says so.
    - **1.2 Data:** download, manifest, and reading with `read_file`;
      one sample per hike or the reason it cannot be one
      (`sample_from_summary`); routes by shape with `route_groups`,
      checked against the log's trail names.
    - **1.3 Methods:** `compare_methods` on all hikes: each method as
      published and with a personal factor, leave one route out, with
      sample and route counts.
    - **1.4 Learning curve:** for 2, 3, ... routes, repeated seeded draws
      of that many routes: the held-out error of model 1 and model 2
      against the number of routes, marked at ALPHA's gates.
    - **1.5 Repeats:** the same-line and same-climb grouping against the
      log's trail names (shares found, false groupings).
    - **1.6 Generated hikes:** the same steps on invented hikes with known
      speeds; the fitted factors must land near the truth.
    - **1.7 Report:** one Markdown/HTML report with tables and charts,
      the ALPHA version, `algorithm_version`, `params_hash`, the seeds,
      and the dataset attribution. Aggregate numbers only.
  - **Milestone 2 --- hikr.org (Kaggle), after milestone 1:** about
    12,000 recorded mountain hikes by many people (questions 1 and 2
    across hikers). Before any use: the rights of the tracks (listed as
    CC0, collected from hikr.org users), timestamps per point, and a
    Kaggle account and API token of the owner's. User names are never
    published, not even shortened; results only by groups of hikes.
  - **Rules:** other people's tracks, names, and coordinates never enter
    ALPHA's repository, its database, the owner's personal fit, or the
    dataset project's repository; only aggregate numbers are published,
    with the dataset and its licence named. The Garmin FIT SDK, if used,
    only there, as an independent check of ALPHA's FIT reader on FIT
    files (ADR-041 keeps it out of ALPHA); HikeAlong has GPX only.
  - **Back into ALPHA:** a result that would change a default, a gate, or
    a threshold becomes an ALPHA phase with its own ADR and measurements;
    the dataset project never changes ALPHA itself. A short summary in
    ALPHA's docs is the next idea below.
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
