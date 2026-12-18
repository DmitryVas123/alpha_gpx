"""Plain text for named stretches and every walk over one (ADR-053)."""

from typing import TextIO

from alpha.application.named_stretches import StretchWalksView
from alpha.cli.render.common import hm
from alpha.domain.named_stretch import MIN_PASSES_FOR_CHANCE, NAMED_STRETCH_CHANCE
from alpha.persistence import NamedStretchRecord


def named_stretch_line(s: NamedStretchRecord) -> str:
    """'#3 "To the hut"  2.40 km  +310 m / -15 m  from activity #12'."""
    if s.ascent_m is not None and s.descent_m is not None:
        elevation = f"+{s.ascent_m:.0f} m / -{s.descent_m:.0f} m"
    else:
        elevation = "elevation unknown"
    source = (
        f"from {s.source_kind} #{s.source_track_id}"
        if s.source_track_id is not None
        else f"from a deleted {s.source_kind}"
    )
    return (
        f'#{s.id} "{s.name}"  {s.distance_m / 1000:.2f} km  {elevation}  {source}'
        f" at {s.start_distance_m / 1000:.2f}-{s.end_distance_m / 1000:.2f} km"
    )


def named_stretch_list(stretches: list[NamedStretchRecord], out: TextIO) -> None:
    if not stretches:
        print(
            "No named stretches. Save one with: "
            "alpha stretch ID --from-km A --to-km B --save NAME",
            file=out,
        )
        return
    for s in stretches:
        print(named_stretch_line(s), file=out)


def stretch_walks(v: StretchWalksView, out: TextIO) -> None:
    """A named stretch and every walk over it, by date."""
    print(named_stretch_line(v.stretch), file=out)
    series = "recorded" if v.dem is None else f"DEM {v.dem.dataset_id}"
    count = len(v.walks)
    print(
        f"  Walked {count} {'time' if count == 1 else 'times'} "
        f"(elevation: {series}; checked {v.activities_compared} activities)",
        file=out,
    )
    low, high = NAMED_STRETCH_CHANCE
    for w in v.walks:
        r, m = w.record, w.measured
        date = "undated" if r.started_at_utc is None else f"{r.started_at_utc:%Y-%m-%d}"
        speed = "" if m.speed_m_s is None else f", {m.speed_m_s * 3.6:.1f} km/h"
        rate = "" if m.ascent_m_h is None else f", +{m.ascent_m_h:.0f} m/h"
        elapsed = "" if m.elapsed_s is None else f", elapsed {hm(m.elapsed_s)}"
        factor = "" if w.speed_factor is None else f", x{w.speed_factor:.2f}"
        ratio = ""
        if w.ratio_to_median is not None:
            ratio = f" ({w.ratio_to_median:.2f} of the median"
            ratio += ", beyond chance)" if w.beyond_chance else ")"
        effort = "" if r.effort is None else f", effort {r.effort}"
        print(
            f"    #{r.id} {r.name or '(no name)'} ({date}; "
            f"{m.start_distance_m / 1000:.2f}-{m.end_distance_m / 1000:.2f} km): "
            f"moving {hm(m.moving_s)}{elapsed}{speed}{rate}{factor}{ratio}{effort}",
            file=out,
        )
        for x in m.warnings:
            print(f"      warning: {x.code} ({x.count} in this stretch)", file=out)
    p = v.pass_params
    print(
        f"  A walk over it: passes its start and then its end within "
        f"{p.end_distance_m:g} m and follows it for at least {p.min_share:.0%} of "
        "both, in the saved direction. Moving time leaves out stops; x = DIN 33466 "
        f"standard time / moving time. With {MIN_PASSES_FOR_CHANCE} or more walks, "
        f"{low:.2f} to {high:.2f} times the median is day-to-day pace.",
        file=out,
    )
    for lo in v.left_out:
        print(f"  left out: #{lo.track_id} {lo.name or ''}: {lo.reason}", file=out)
