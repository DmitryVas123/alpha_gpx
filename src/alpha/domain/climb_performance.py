"""How one walk went up one climb (Phase 16.3, ADR-040): times and rates on
an uphill climb section.

-   Moving time on the climb is the moving clock of pacing (ADR-033) over
    the section's profile bins; stops and recording gaps are apart.
-   Elapsed time is the time in those bins, stops included (as the climb
    table and the fastest climb of Progress).
-   The ascent rate is the section's net gain per moving hour.
-   The speed factor is the DIN 33466 standard's moving time for the
    section's distance, ascent, and descent, over the walk's moving time
    (1.0: as fast as the standard; above 1: faster). Ascent and descent per
    bin are scaled to the activity's own (hysteresis) totals, as pacing.

Descriptive only: it says how long a walk took on a climb, not why.
"""

from dataclasses import dataclass

import numpy as np

from alpha.domain.analysis import Analysis
from alpha.domain.climbs import Direction, climb_elapsed_s
from alpha.domain.pacing import moving_s_per_bin, scaled_up_down
from alpha.domain.scenarios import (
    DIN_33466_STANDARD,
    ScenarioInputs,
    din33466_breakdown,
)
from alpha.domain.track import Track

# Moving time of the same climb, one walk over another, by the same hiker on
# generated hikes (scripts/eval_same_climb.py, 10-90 % over four seeds of 40
# climbs): a ratio in this range is not distinguishable from day-to-day pace
# (ADR-040).
CLIMB_CHANCE = (0.91, 1.10)


@dataclass(frozen=True)
class ClimbAttempt:
    track_id: int
    climb_index: int  # in the walk's analysis
    score: float  # overlap with the reference climb (both ways); 1 for itself
    length_m: float
    gain_m: float  # net, of this walk's climb section
    moving_s: float | None  # None without usable timestamps (a plan)
    elapsed_s: float | None
    din_moving_s: float | None  # None without elevation

    @property
    def rate_m_h(self) -> float | None:
        if self.moving_s is None or self.moving_s <= 0:
            return None
        return self.gain_m / self.moving_s * 3600

    @property
    def speed_factor(self) -> float | None:
        if self.din_moving_s is None or self.moving_s is None or self.moving_s <= 0:
            return None
        return self.din_moving_s / self.moving_s


def against_reference(
    attempt: ClimbAttempt, reference: ClimbAttempt
) -> tuple[float | None, bool | None]:
    """The walk's moving time on the reference's climb at its own pace, minus
    the reference's moving time, and whether that is outside ``CLIMB_CHANCE``.

    Two walks of the same climb have climb sections of slightly different
    size (a section that starts or ends a few bins apart): their raw moving
    times compare different climbs. At the walk's pace (its speed factor) the
    reference's climb takes the reference's standard time over that factor;
    for two sections of the same size this is the plain difference (UX
    session 2026-12-27). None without times or elevation."""
    if attempt is reference:
        return None, None
    factor, ref_factor = attempt.speed_factor, reference.speed_factor
    if factor is None or ref_factor is None or factor <= 0:
        return None, None
    assert reference.din_moving_s is not None and reference.moving_s is not None
    ratio = ref_factor / factor  # the walk's time over the reference's
    low, high = CLIMB_CHANCE
    vs = reference.din_moving_s / factor - reference.moving_s
    return vs, not low <= ratio <= high


def climb_attempt(
    track_id: int,
    track: Track,
    analysis: Analysis,
    climb_index: int,
    score: float = 1.0,
) -> ClimbAttempt:
    """The walk's times on its own uphill climb section ``climb_index``."""
    c = analysis.climbs[climb_index]
    if c.direction is not Direction.UP:
        raise ValueError("a climb attempt needs an uphill climb section")
    bins = analysis.profile
    inside = slice(c.start_bin, c.end_bin + 1)
    per_bin = moving_s_per_bin(track, bins, analysis)
    moving = None if per_bin is None else float(per_bin[inside].sum())
    change = np.array(
        [b.ele_change_m if b.ele_change_m is not None else np.nan for b in bins]
    )
    up_down = None
    if not np.isnan(change).any():
        up_down = scaled_up_down(change, analysis)
    din = None
    if up_down is not None:
        din = din33466_breakdown(
            ScenarioInputs(
                c.length_m,
                float(up_down[0][inside].sum()),
                float(up_down[1][inside].sum()),
            ),
            DIN_33466_STANDARD,
        ).moving_s
    return ClimbAttempt(
        track_id,
        climb_index,
        score,
        c.length_m,
        c.elevation_change_m,
        moving,
        climb_elapsed_s(bins, c),
        din,
    )
