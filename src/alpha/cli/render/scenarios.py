"""Plain text for scenarios, heights, plan against activity, alternatives, plan
export, way back, and daylight.
"""

from pathlib import Path
from typing import TextIO

from alpha.application.alternatives import Alternatives
from alpha.application.export import PlanExport
from alpha.application.scenarios import PlanAgainstActivity, ScenarioView
from alpha.application.tracks import (
    RouteInfo,
)
from alpha.cli.render.common import hm, km, m
from alpha.cli.render.tracks import attribution, elevation_line, record_line
from alpha.domain.daylight import DaylightClock, light_at
from alpha.domain.heights import HeightProfile
from alpha.domain.scenarios import (
    SCENARIO_METHODS,
    clock_times,
    format_clock,
)
from alpha.report import (
    CLOCK_NOTE,
    DAYLIGHT_NOTE,
)

# --- scenarios ----------------------------------------------------------------------


def scenarios(
    v: ScenarioView,
    out: TextIO,
    start_s: float | None = None,
    day_light: DaylightClock | None = None,
) -> None:
    r = v.result
    a = r.assumptions
    spec = SCENARIO_METHODS[r.method]
    print(record_line(v.record), file=out)
    print(
        f"method {r.method} v{r.method_version} ({spec.description}); "
        f"analysis {r.algorithm_version}, params {r.params_hash[:12]}",
        file=out,
    )
    print(elevation_line(v.dem), file=out)
    print("All durations below are ESTIMATES from the stated assumptions.", file=out)

    source = f"{a.source}: {a.label}" if a.label else str(a.source)
    print(file=out)
    print(f"  Assumptions ({source})", file=out)
    if spec.uses_din_speeds:
        print(
            f"    horizontal {a.horizontal_speed_m_h / 1000:.3g} km/h, "
            f"ascent {a.ascent_rate_m_h:.0f} m/h, "
            f"descent {a.descent_rate_m_h:.0f} m/h, "
            f"breaks {hm(a.break_s)}, delay {hm(a.delay_s)}",
            file=out,
        )
    else:
        print(
            f"    the method's own published speeds; "
            f"breaks {hm(a.break_s)}, delay {hm(a.delay_s)}",
            file=out,
        )
    if v.personal is not None:
        q = v.personal
        print(
            f"    fitted with model '{q.model}' on {q.n_activities} activities, "
            f"{q.n_routes} routes (effort '{q.effort}'); leave-one-route-out "
            f"error median {q.median_abs_error:.0%}",
            file=out,
        )
    print("  Inputs (calculated from the track)", file=out)
    print(
        f"    distance {km(r.inputs.distance_m)}, ascent {m(r.inputs.ascent_m)}, "
        f"descent {m(r.inputs.descent_m)}",
        file=out,
    )

    print(file=out)
    print(
        f"  {'Scenario':<10}{'speed':>7}{'horizontal':>12}{'vertical':>10}"
        f"{'moving':>10}{'breaks+delay':>14}{'total':>10}",
        file=out,
    )
    for s in r.scenarios:
        b = s.breakdown
        print(
            f"  {s.label:<10}{'x' + format(s.speed_multiplier, '.3g'):>7}"
            f"{hm(b.horizontal_s):>12}{hm(b.vertical_s):>10}{hm(b.moving_s):>10}"
            f"{hm(b.break_s + b.delay_s):>14}{hm(s.estimated_duration_s):>10}",
            file=out,
        )

    if v.observed:
        print(file=out)
        print("  Observed (recorded activity times, not estimates)", file=out)
        for o in v.observed:
            print(
                f'    #{o.track_id} "{o.name or "(unnamed)"}" ({o.relation}): '
                f"moving {hm(o.moving_time_s)}, elapsed {hm(o.elapsed_time_s)}",
                file=out,
            )
            if o.implied_speed_multiplier is not None:
                print(
                    f"      on its own distance and ascent, the method matches this "
                    f"moving time at x{o.implied_speed_multiplier:.2f} speed "
                    "(one activity: a reference point, not a personal model)",
                    file=out,
                )

    if r.timeline:
        print(file=out)
        labels = [s.label for s in r.scenarios]
        base = labels.index("baseline") if "baseline" in labels else 0
        print(
            "  Timeline (moving time from the start, estimated): " + " / ".join(labels),
            file=out,
        )
        clocks = None if start_s is None else clock_times(r, start_s)
        for i, p in enumerate(r.timeline):
            ele = "" if p.elevation_m is None else f"{p.elevation_m:>6.0f} m"
            times = " / ".join(hm(m) for m in p.moving_s)
            if clocks is not None:
                times += "   " + " / ".join(format_clock(c) for c in clocks[i])
                if day_light is not None:
                    light = light_at(day_light, clocks[i][base])
                    times += "" if light == "day" else f"  ({_LIGHT[light]})"
            print(
                f"    km {p.distance_m / 1000:>5.1f} {ele}  {p.kind:<10} {times}",
                file=out,
            )
        if start_s is None:
            print(
                "    Breaks are not placed along the route; times are not a schedule.",
                file=out,
            )
        else:
            print(
                f"    Start {format_clock(start_s)}. {CLOCK_NOTE}",
                file=out,
            )
    if day_light is not None:
        daylight_lines(day_light, out)
    if r.heights is not None:
        height_lines(r.heights, out)

    print(file=out)
    print("  Notes", file=out)
    for note in r.uncertainty_notes:
        print(f"    - {note}", file=out)
    attribution([v.dem], out)


def height_lines(h: HeightProfile, out: TextIO) -> None:
    """Phase 15.11: height bands (highest first) and climbing stretches."""
    print(file=out)
    print(
        "  Elevation along the way (estimated moving time, baseline, no breaks):",
        file=out,
    )
    for b in h.bands:
        band = f"{b.from_m:.0f}-{b.to_m:.0f} m"
        print(
            f"    {band:>11}  {b.distance_m / 1000:>5.1f} km  {hm(b.moving_s)}",
            file=out,
        )
    drop = f"{h.params.stretch_drop_m:g}"
    if not h.stretches:
        print(f"    No climb of {h.params.stretch_min_gain_m:g} m or more.", file=out)
    for x in h.stretches:
        ele = (
            ""
            if x.from_elevation_m is None or x.to_elevation_m is None
            else f", {x.from_elevation_m:.0f} to {x.to_elevation_m:.0f} m"
        )
        dips = f" (dips {x.descent_m:.0f} m)" if round(x.descent_m) > 0 else ""
        print(
            f"    climbing km {x.start_distance_m / 1000:.1f}-"
            f"{x.end_distance_m / 1000:.1f}{ele}: +{x.ascent_m:.0f} m{dips}, "
            f"{hm(x.moving_s)}",
            file=out,
        )
    print(
        f"    Climbing stretches: no descent of more than {drop} m in between. "
        "Elevation only, not conditions.",
        file=out,
    )


def plan_against_activity(p: PlanAgainstActivity | None, out: TextIO) -> None:
    if p is None:
        return
    print(file=out)
    print(
        f"Plan #{p.plan_id} against activity #{p.activity_id} (moving time, no breaks)",
        file=out,
    )
    print(
        f"  recorded on #{p.activity_id}: {hm(p.recorded_moving_s)} (observed)",
        file=out,
    )
    for e in p.estimates:
        lo, hi = e.range_s
        print(
            f"  estimated, {e.label}: {hm(e.moving_s)} ({hm(lo)}-{hm(hi)})",
            file=out,
        )
    print(
        "  The activity may have taken another line or met other conditions; the "
        "difference is what happened, not a judgement.",
        file=out,
    )
    if not p.points:
        return
    print(file=out)
    print(
        "  Per point (moving time from the start; recorded where the activity "
        "passed the point):",
        file=out,
    )
    names = "  ".join(
        f"{'DIN' if e.source == 'preset' else 'your speeds':>14}" for e in p.estimates
    )
    print(
        f"    {'km':>5}  {'point':<10}  {names}  {'recorded':>9}  {'elapsed':>9}",
        file=out,
    )
    for x in p.points:
        est = "  ".join(f"{hm(v):>14}" for v in x.estimated_s)
        if x.recorded_moving_s is None and x.offset_m is None:
            rec = f"{'not passed':>9}  {'':>9}"
        else:
            rec = f"{hm(x.recorded_moving_s):>9}  {hm(x.recorded_elapsed_s):>9}"
        print(f"    {x.distance_m / 1000:>5.1f}  {x.kind:<10}  {est}  {rec}", file=out)
    if not p.start_passed:
        print(
            "  The activity did not pass the plan's start: recorded times count "
            "from the activity's own start.",
            file=out,
        )


def alternatives(v: Alternatives, out: TextIO) -> None:
    """Columns side by side; nothing is ranked."""
    items = v.items
    width = 24

    def row(label: str, values: list[str]) -> None:
        print(f"  {label:<22}" + "".join(f"{x:>{width}}" for x in values), file=out)

    row("", [f"#{a.record.id}" for a in items])
    row("", [(a.record.name or "(unnamed)")[: width - 2] for a in items])
    row("kind", [str(a.record.kind) for a in items])
    row("distance", [km(a.distance_m) for a in items])
    row("ascent / descent", [f"{m(a.ascent_m)} / {m(a.descent_m)}" for a in items])
    row("highest point", [m(a.max_elevation_m) for a in items])
    row("steeper than 25 %", [km(a.steep_m) for a in items])
    row("climbs, largest", [f"{a.climbs}, {m(a.largest_climb_m)}" for a in items])
    for source, label in (
        ("preset", "est. DIN standard"),
        ("fitted", "est. your speeds"),
    ):
        if not any(x.source == source for a in items for x in a.estimates):
            continue
        values = []
        for a in items:
            found = next((x for x in a.estimates if x.source == source), None)
            if found is None:
                values.append("-")
                continue
            lo, hi = found.range_s
            values.append(f"{hm(found.moving_s)} ({hm(lo)}-{hm(hi)})")
        row(label, values)
    if v.osm_available:
        for key in ("path", "track", "road"):
            values = []
            for a in items:
                paths = a.paths
                share = (
                    paths.by_category_m.get(key, 0.0) / paths.total_m
                    if paths and paths.total_m
                    else None
                )
                values.append("-" if share is None else f"{share:.0%}")
            row(f"{key} (as mapped)", values)
    print(
        "  Not ranked. Estimates exclude breaks; which route suits the day is your "
        "decision.",
        file=out,
    )


def plan_export(v: PlanExport, path: Path, out: TextIO) -> None:
    """Names and descriptions only: the file's coordinates are never printed."""
    name = v.record.name or "(unnamed)"
    print(
        f"Wrote {path}: plan #{v.record.id} {name} with {len(v.waypoints)} "
        f"waypoints, estimated with {v.assumptions}.",
        file=out,
    )
    for w in v.waypoints:
        print(f"  {w.name}", file=out)
        print(f"    {w.description}", file=out)
    print(
        "The file contains the route's coordinates: share it as you would the "
        "original GPX.",
        file=out,
    )


def route(r: RouteInfo | None, track_id: int, out: TextIO) -> None:
    """A planned route's way back (Phase 15): distances only."""
    if r is None:
        return
    if r.return_way is None:
        if r.end_to_start_m is not None and r.end_to_start_m > 500:
            print(
                f"  One way: the end is {km(r.end_to_start_m)} from the start "
                f"(straight line). For a way back: alpha edit {track_id} --return same",
                file=out,
            )
        return
    way = (
        "the same way back"
        if r.return_way == "same"
        else f"back by planned route #{r.return_track_id}"
        + (" (reversed)" if r.back_reversed else "")
    )
    print(f"  There and back: {way}; values above cover both legs", file=out)
    for name, leg in zip(("out", "back"), r.legs, strict=False):
        s = leg.summary
        print(
            f"    {name:<5} {km(s.distance_m)}, ascent {m(s.ascent_m)}, "
            f"descent {m(s.descent_m)}",
            file=out,
        )
    if r.gap_m:
        print(f"    gap between the legs {m(r.gap_m)} (not counted)", file=out)


_LIGHT = {"dawn": "before sunrise", "dusk": "after sunset", "dark": "dark"}


def daylight_lines(d: DaylightClock, out: TextIO) -> None:
    """Sunrise and sunset at the start (Phase 15.9): times only."""
    sign = "-" if d.utc_offset_s < 0 else "+"
    zone = f"UTC{sign}{format_clock(abs(d.utc_offset_s))}"
    if d.polar == "day":
        events = "the sun does not set"
    elif d.polar == "night":
        events = "the sun does not rise"
    else:
        names = (
            ("civil dawn", d.civil_dawn_s),
            ("sunrise", d.sunrise_s),
            ("sunset", d.sunset_s),
            ("civil dusk", d.civil_dusk_s),
        )
        events = ", ".join(
            f"{name} {format_clock(s)}" for name, s in names if s is not None
        )
    print(file=out)
    print(f"  Daylight on {d.day.isoformat()} ({zone}): {events}", file=out)
    print(f"    {DAYLIGHT_NOTE}", file=out)
