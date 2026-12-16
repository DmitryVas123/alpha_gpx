"""Plain text for progress over many activities."""

from typing import TextIO

from alpha.application.progress import ProgressView
from alpha.cli.render.climbs import _climb_times
from alpha.cli.render.common import hm

_BEST_LABELS = {
    "longest": "longest",
    "most_ascent": "most ascent",
    "highest": "highest point",
    "longest_moving": "longest moving time",
    "fastest_climb": "fastest climb",
}


def progress(v: ProgressView, out: TextIO) -> None:
    f = v.baseline.fit
    print(f"Progress: {len(v.points)} activities (observed values)", file=out)
    if f.multiplier is not None and f.single_interval is not None:
        lo, hi = f.single_interval
        print(
            f"  Fitted band ({v.baseline.baseline_params.effort} efforts, "
            f"{f.n_groups} routes): x{f.multiplier:.2f}, one hike x{lo:.2f}..x{hi:.2f}",
            file=out,
        )
    else:
        print(
            f"  No fitted band: {f.n_groups} of {f.min_groups} routes with effort "
            f"'{v.baseline.baseline_params.effort}'.",
            file=out,
        )
    print("  Speed factor vs DIN 33466 standard, by date:", file=out)
    for a in v.points:
        day = a.started_at_utc.strftime("%Y-%m-%d") if a.started_at_utc else "undated"
        factor = "-" if a.speed_factor is None else f"x{a.speed_factor:.2f}"
        effort = str(a.effort) if a.effort else "not stated"
        mark = "  (in fit)" if a.in_fit else ""
        print(f"    {day}  #{a.track_id:<4} {factor:>6}  {effort:<10}{mark}", file=out)
    if v.months:
        print("  Months (UTC):", file=out)
    for m in v.months:
        ascent = "-" if m.ascent_m is None else f"{m.ascent_m:.0f} m"
        moving = "-" if m.moving_time_s is None else hm(m.moving_time_s)
        print(
            f"    {m.period}  {m.activities} act.  {m.distance_m / 1000:7.2f} km  "
            f"{ascent:>8}  {moving:>8}",
            file=out,
        )
    if v.bests:
        print("  Personal bests:", file=out)
    for b in v.bests:
        value = {
            "m": f"{b.value / 1000:.2f} km"
            if b.key == "longest"
            else f"{b.value:.0f} m",
            "s": hm(b.value),
            "m/h": f"{b.value:.0f} m/h",
        }[b.unit]
        print(
            f"    {_BEST_LABELS[b.key]:<20} {value:>10}  #{b.point.track_id}", file=out
        )
    print(f"  Repeated routes: {len(v.repeated)}", file=out)
    for r in v.repeated:
        times = ", ".join(
            f"#{a.track_id} "
            + ("-" if a.moving_time_s is None else hm(a.moving_time_s))
            for a in r.activities
        )
        print(f"    route #{r.route}: {times}", file=out)
    print(
        f"  Same line, by shape: {len(v.same_line)} "
        f"(each follows the other by at least "
        f"{v.route_group_params.min_share:.0%})",
        file=out,
    )
    moving_s = {a.track_id: a.moving_time_s for a in v.points}
    way = {True: "", False: " (reversed)", None: " (direction unclear)"}
    for g in v.same_line:
        parts = []
        for member in g.members:
            t = moving_s[member.track_id]
            parts.append(
                f"#{member.track_id} {'-' if t is None else hm(t)}"
                f"{way[member.same_direction]}"
            )
        print(f"    {', '.join(parts)}", file=out)
    print(f"  Climbs walked more than once, by shape: {len(v.climbs)}", file=out)
    for rc in v.climbs:
        print(
            "    " + ", ".join(f"#{a.track_id} {_climb_times(a)}" for a in rc.attempts),
            file=out,
        )
    for x in v.left_out:
        print(f"  #{x.track_id} not included: {x.reason}", file=out)
    print(
        "  Points only: ALPHA does not claim a trend over time. "
        "Fastest climb includes stops on the climb.",
        file=out,
    )
