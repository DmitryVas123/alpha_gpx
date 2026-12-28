"""Plain text for every walk up a track's climbs."""

from typing import TextIO

from alpha.application.climbs import ClimbsView
from alpha.cli.render.common import hm
from alpha.cli.render.tracks import record_line
from alpha.domain.climb_performance import CLIMB_CHANCE, ClimbAttempt, against_reference


def _climb_times(a: ClimbAttempt) -> str:
    """Moving time and rate on a climb: "0:42 h, 430 m/h"."""
    if a.moving_s is None:
        return "no times"
    rate = "" if a.rate_m_h is None else f", {a.rate_m_h:.0f} m/h"
    return f"{hm(a.moving_s)}{rate}"


def climbs(v: ClimbsView, out: TextIO) -> None:
    """Each uphill climb of a track and every walk up the same climb."""
    print(record_line(v.record), file=out)
    p = v.params
    if not v.climbs:
        print("  No uphill climb section.", file=out)
    series = "recorded" if v.dem is None else f"DEM {v.dem.dataset_id}"
    low, high = CLIMB_CHANCE
    for w in v.climbs:
        c = w.climb
        others = len(w.attempts) - 1
        print(
            f"  Climb at {c.start_distance_m / 1000:.1f}-"
            f"{c.end_distance_m / 1000:.1f} km, +{c.elevation_change_m:.0f} m, "
            f"{c.mean_gradient_percent:.0f} % (elevation: {series}): "
            f"walked up on {others} other "
            f"{'occasion' if others == 1 else 'occasions'}",
            file=out,
        )
        first = w.attempts[0]
        for a in w.attempts:
            r = v.records[a.track_id]
            date = (
                "undated"
                if r.started_at_utc is None
                else f"{r.started_at_utc:%Y-%m-%d}"
            )
            role = "this track" if a is first else f"{a.score:.0%} shared"
            factor = "" if a.speed_factor is None else f", x{a.speed_factor:.2f}"
            elapsed = "" if a.elapsed_s is None else f", elapsed {hm(a.elapsed_s)}"
            effort = "" if r.effort is None else f", effort {r.effort}"
            vs = ""
            diff_s, beyond = against_reference(a, first)
            if diff_s is not None:
                minutes = round(diff_s / 60)
                vs = (
                    "; same time"
                    if minutes == 0
                    else f"; {abs(minutes)} min {'slower' if minutes > 0 else 'faster'}"
                )
                if beyond:
                    vs += " (beyond chance)"
            print(
                f"    #{a.track_id} {r.name or '(no name)'} ({date}; {role}): "
                f"{_climb_times(a)}{elapsed}{factor}{effort}{vs}",
                file=out,
            )
    print(
        f"  The same climb: an uphill climb section within {p.max_distance_m:g} m "
        f"for at least {p.min_share:.0%} of both (checked "
        f"{v.activities_compared} other activities). Moving time leaves out "
        "stops; x = DIN 33466 standard time / moving time. Between walks by the "
        f"same hiker, {low:.2f} to {high:.2f} times is day-to-day pace. Each walk "
        "is set against the first on the first walk's climb, at its own pace "
        "(x), as climb sections of one climb can start or end a little apart.",
        file=out,
    )
    for lo in v.left_out:
        print(f"  left out: #{lo.track_id} {lo.name or ''}: {lo.reason}", file=out)
