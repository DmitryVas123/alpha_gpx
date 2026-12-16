"""Plain text for trips of several days."""

from collections.abc import Sequence
from typing import TextIO

from alpha.application.trips import Total, TripDayView, TripView
from alpha.cli.render.baseline import _plural
from alpha.cli.render.common import _signed, hm, km, m
from alpha.domain.scenarios import (
    format_clock,
)
from alpha.persistence import TripRecord
from alpha.report import (
    DAYLIGHT_NOTE,
    TRIP_NOTES,
)

# --- trips (Phase 17.3, ADR-042) ----------------------------------------------------


def trip_list(trips: Sequence[TripRecord], out: TextIO) -> None:
    if not trips:
        print("No trips yet. Create one: alpha trip create NAME", file=out)
        return
    for t in trips:
        first = "" if t.first_date is None else f", from {t.first_date.isoformat()}"
        days = _plural(len(t.days), "day", "days")
        print(f"#{t.id} {t.name} ({days}{first})", file=out)
        for d in t.days:
            parts = []
            if d.planned_track_id is not None:
                parts.append(f"plan #{d.planned_track_id}")
            if d.activity_track_id is not None:
                parts.append(f"activity #{d.activity_track_id}")
            if d.start_s is not None:
                parts.append(f"start {format_clock(d.start_s)}")
            print(f"  day {d.position}: {', '.join(parts) or 'empty'}", file=out)


def _range(values: dict[str, float]) -> str:
    """'about 5:10 h (4:30 h to 6:00 h)' from scenario labels."""
    base = values.get("baseline")
    low, high = values.get("faster"), values.get("slower")
    text = f"about {hm(base)}"
    if low is not None and high is not None:
        text += f" ({hm(low)} to {hm(high)})"
    return text


def _total(t: Total, unit: str) -> str:
    value = km(t.value) if unit == "km" else hm(t.value) if unit == "h" else m(t.value)
    return value


def _trip_day(d: TripDayView, out: TextIO) -> None:
    head = [f"Day {d.position}"]
    if d.date is not None:
        head.append(d.date.isoformat())
    if d.start_s is not None:
        head.append(f"start {format_clock(d.start_s)}")
    print(", ".join(head), file=out)
    if d.plan is not None:
        name = d.plan.name or "(unnamed)"
        if d.estimate is None:
            print(
                f"  plan #{d.plan.id} {name}: no estimate ({d.estimate_problem})",
                file=out,
            )
        else:
            r = d.estimate.result
            i = r.inputs
            moving = {s.label: s.breakdown.moving_s for s in r.scenarios}
            print(
                f"  plan #{d.plan.id} {name}: {km(i.distance_m)}, +{m(i.ascent_m)} / "
                f"-{m(i.descent_m)}, moving {_range(moving)}",
                file=out,
            )
            if d.start_s is not None:
                end = {s.label: d.start_s + s.estimated_duration_s for s in r.scenarios}
                base = end.get("baseline")
                if base is not None:
                    print(f"    end about {format_clock(base)}", file=out)
        light = d.daylight
        if light is not None:
            times = [
                (label, value)
                for label, value in (
                    ("sunrise", light.sunrise_s),
                    ("sunset", light.sunset_s),
                    ("civil dusk", light.civil_dusk_s),
                )
                if value is not None
            ]
            text = ", ".join(f"{label} {format_clock(v)}" for label, v in times)
            print(f"    daylight: {text or light.polar}", file=out)
    if d.activity is not None:
        name = d.activity.name or "(unnamed)"
        s = d.recorded
        if s is None:
            print(f"  activity #{d.activity.id} {name}: {d.recorded_problem}", file=out)
        else:
            line = (
                f"  activity #{d.activity.id} {name}: {km(s.distance_m)}, "
                f"+{m(s.ascent_m)}, moving {hm(s.moving_time_s)}"
            )
            if d.recorded_minus_estimate_s is not None:
                diff = _signed(d.recorded_minus_estimate_s, "h")
                line += f" ({diff} against the estimate)"
            if d.plan is not None and not d.follows_plan:
                line += "; not linked to this plan"
            print(line, file=out)


def trip(v: TripView, out: TextIO) -> None:
    t = v.trip
    first = "" if t.first_date is None else f" from {t.first_date.isoformat()}"
    if v.personal is not None:
        speeds = f"your speeds ({v.personal.model}, {v.personal.n_routes} routes)"
    else:
        speeds = "the DIN 33466 standard speeds"
    days = _plural(len(t.days), "day", "days")
    print(f"#{t.id} {t.name}: {days}{first}, times with {speeds}", file=out)
    if v.params.elevation != "recorded":
        print(f"  elevation: {v.params.elevation}", file=out)
    for d in v.days:
        _trip_day(d, out)
    c = v.totals
    if c.estimated_days:
        print(
            f"Planned, {c.estimated_days} of {len(v.days)} days: "
            f"{_total(c.distance_m, 'km')}, +{_total(c.ascent_m, 'm')} / "
            f"-{_total(c.descent_m, 'm')}, moving {_range(c.moving_s)}",
            file=out,
        )
    if c.recorded_days:
        print(
            f"Recorded, {c.recorded_days} of {len(v.days)} days: "
            f"{_total(c.recorded_distance_m, 'km')}, "
            f"+{_total(c.recorded_ascent_m, 'm')}, "
            f"moving {_total(c.recorded_moving_s, 'h')}",
            file=out,
        )
    for note in TRIP_NOTES:
        print(f"  {note}", file=out)
    if any(d.daylight is not None for d in v.days):
        print(f"  {DAYLIGHT_NOTE}", file=out)
