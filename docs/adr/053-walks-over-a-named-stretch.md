# ADR-053: Finding a walk over a named stretch

-   Status: Accepted
-   Date: 2026-12-18
-   Phase: 23.1

## Context

Phase 23 lets a hiker save a stretch of the profile (ADR-048) under a name,
"the climb to the hut", and compare every walk over it. The owner chose
(2026-12-18): stretches from plans and activities; only walks in the saved
direction; the stretch keeps its own line, so it outlives the track it was
cut from.

Same-line groups (ADR-032) compare whole walks, and the same climb (ADR-040)
compares whole climb sections. A named stretch is any range the hiker
chose, and the walks over it start and end anywhere: they join the stretch
from a side path, walk it twice on a lap, or leave it for a detour. ALPHA
has to find the part of each walk that is the stretch, without being told
where it is.

## Decision

`alpha.domain.named_stretch`, pure like the rest of the domain:

-   **The line:** `stretch_line(track, analysis, from_m, to_m)` cuts the
    points of the stretch, widened to whole profile bins as the stretch's
    numbers are (ADR-048): from the last point at or before the first bin's
    start to the first point at or after the last bin's end, source segments
    kept. The same cut as the same climb's line (`profile.points_between`).
    A line shorter than 200 m is refused: it cannot be told apart from
    walking past its ends.
-   **A pass** (`passes_over(line, walk, min_step_m)`), in this order:
    1.  the walk passes the line's start within 100 m;
    2.  then the line's end within 100 m, after covering at least half the
        line's length (so a stretch that ends near its start is not passed
        at once);
    3.  the piece of the walk between the two follows the line, and the line
        the piece, by at least 90 % both ways (the overlap of ADR-032:
        50 m reach, samples every 25 m), and does not go the other way along
        it (`same_direction`, as ADR-032).
-   **Each end is the nearest point while the walk is close:** within the
    first visit to the reach, the point nearest the end, looked for until
    the walk is more than 200 m (twice the reach) away. The first run of
    points within 100 m alone was not enough: GPS noise can put a point
    just outside the reach, end that run early, and so end the pass up to
    100 m before the line's end (UX session, Phase 23.5: the source walk
    of a stretch saved at 1.00–3.60 km was listed at 1.00–3.50 km). The
    evaluation gives the same passes on all five seeds; the shortest piece
    measured grows from 0.891 to 0.930 of the line (seed 4).
-   **After a pass** the search goes on from its end, so a lap passes twice.
    After a refused candidate it goes on from where the walk leaves the
    start's reach, at least one point later.
-   **The ends' reach is 100 m, not 50 m:** the line is widened to whole
    bins, so it can begin up to a bin (50 m) before the junction where
    another walk joins it. With 50 m, 1 to 2 of 20 walks that joined from
    another side were missed on each seed.
-   **A pass is a range of the walk** (`from_m`, `to_m` on its profile).
    `measure_pass` measures it as a stretch of the walk (ADR-048) with its
    ends snapped to the nearest profile bin edges, not widened: a pass
    starts at the walk's point nearest the line's start, often a few metres
    before a bin edge, and widening added a whole 50 m bin at each end
    (the source walk measured 1.95–5.05 km for a stretch of 2.00–5.00 km).
    Nothing else leaves the module: no coordinates.
-   **"Beyond chance":** `NAMED_STRETCH_CHANCE` = (0.92, 1.08), on each
    pass's speed factor (DIN 33466 time over moving time, as ADR-034)
    divided by the median of the stretch's passes, with at least three
    passes. The factor, not the time, as the parts of the walks measured
    differ a little in length and climb.

## Measurements

`scripts/eval_named_stretch.py`, invented places only: 20 places per seed,
each a core of 1.2 to 3 km in three legs with bends of 60 to 110 degrees,
winding by up to 40 m, over rolling ground. The stretch is saved from the
first walk at the core's distances. Every place has twelve walks, analysed
as activities (GPS and barometer noise) and timed by DIN 33466 with local
pace noise, the same hiker every time:

-   a pass expected: the source walk, a second walk the same way, a walk
    that comes and goes by other sides, a lap (2 passes), and a walk with a
    4-minute recording gap inside: 120 passes per seed;
-   no pass expected: reversed, the upper half, the lower half, a parallel
    path 120 m away, a shortcut skipping 7 to 30 % of the stretch, and a
    detour (a spur of 30 % of the core, there and back);
-   a corner cut at the first bend (1 to 12 % skipped), counted apart.

Passes found, by `min_share` (all five seeds, 600 expected passes):

| min_share | False passes | Missed | Corner cuts passed (of 100) | They skipped up to |
|---|---|---|---|---|
| 0.80 | 0 | 0 | 48 | 10.8 % |
| 0.85 | 0 | 0 | 18 | 8.9 % |
| **0.90** | **0** | **0** | **4** | **3.4 %** |
| 0.95 | 0 | 7 (6 gap walks, 1 joining from a side) | 1 | 1.5 % |

0.90 refuses every walk that leaves the stretch for more than a corner and
keeps every walk over it, the recording gaps included. At 0.95 a gap's
missing piece, or a junction inside the line's first bin, costs the overlap
enough to miss the walk.

The noise floor at 0.90, each pass measured with `measure_pass`: the
speed factor over the stretch / the place's median, 100 passes per seed:

| Seed | Median | 10–90 % | A pass with a 4-minute gap |
|---|---|---|---|
| 1 | 1.000 | 0.957–1.063 | 1.059 |
| 2 | 1.000 | 0.937–1.074 | 1.074 |
| 3 | 1.000 | 0.960–1.049 | 1.082 |
| 4 | 1.000 | 0.932–1.048 | 1.061 |
| 5 | 1.000 | 0.923–1.043 | 1.043 |

(0.92, 1.08) spans these, the same as three stretches of ADR-034. As in
ADR-040, a walk outside the range is "beyond chance", not a finding about
fitness: real days vary more than this noise model. A recording gap inside
the stretch shifts the factor by 4 to 8 %, at the edge of the range; the report
shows the gap's warning beside the pass (23.3).

Searching every walk for one stretch takes about 0.5 s for 240 walks
(2 ms a walk), most of it the overlap of candidate pieces; walks whose
bounding box is more than 100 m from the line's are skipped first.

Two faults the evaluation found and fixed before these numbers: the first
detour walks left from a bend, so on some places the spur ran back along
another leg of the stretch (such a walk really stays on the stretch; the
spur now leaves from the middle leg, away from the line). And a refused
candidate at the very edge of the start's reach restarted the search at
the same point: `first_passes` projects around the walk, the restart
around the start, and the two disagreed by a fraction of a metre. The
restart is now always after the candidate.

## Alternatives considered

-   **The same-climb rule (whole lines, 0.8):** it needs both lines cut at
    the same places; a walk over a named stretch is not cut at all. And at
    0.8 corner cuts skipping up to 11 % passed, so their times would be
    compared with full walks.
-   **The nearest approach to each end, not the first:** a lap would count
    once, and a walk that passes the start, wanders, and comes back would
    take the wrong start.
-   **Map matching the walk onto the line point by point** (dynamic time
    warping, a hidden Markov model): more exact at the ends, but slower, a
    new algorithm to validate, and not needed for a time over 0.2 km or
    more.
-   **Walks the other way, swapped:** the owner chose one direction; up and
    down a climb are different efforts. A second stretch saved the other
    way covers it.

## Consequences

-   A named stretch shorter than 200 m is refused when it is saved (23.2).
-   A walk that cuts a corner by a few per cent still passes; one that cuts
    more does not appear at all, rather than with a shorter time.
-   The thresholds come from generated walks. Real walks over a saved
    stretch will show whether junctions and GPS noise behave the same way;
    the report states how many passes it found and lists each one.
