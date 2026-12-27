"""Duration scenarios, plan against activity, heights, daylight, and their notes."""

from collections.abc import Sequence
from typing import Any

from alpha.application.baseline import PersonalAssumptions
from alpha.application.scenarios import ObservedTime, PlanAgainstActivity
from alpha.domain.daylight import DaylightClock, light_at
from alpha.domain.heights import HeightProfile
from alpha.domain.scenarios import (
    SCENARIO_METHODS,
    ScenarioResult,
    clock_times,
    format_clock,
)
from alpha.domain.text import msg
from alpha.persistence import DemProfileRecord
from alpha.report.baseline import _personal_report
from alpha.report.common import REPORT_FORMAT_VERSION, _round, elevation_series_report


def _plan_report(p: PlanAgainstActivity | None) -> dict[str, Any] | None:
    """The plan's estimated moving time next to the recorded one (14.2)."""
    if p is None:
        return None
    return {
        "plan_id": p.plan_id,
        "activity_id": p.activity_id,
        "recorded": {
            "provenance": "observed",
            "moving_time_s": _round(p.recorded_moving_s, 0),
            "elapsed_time_s": _round(p.recorded_elapsed_s, 0),
        },
        "estimates": [
            {
                "provenance": "estimated",
                "source": e.source,
                "label": e.label,
                "moving_s": round(e.moving_s),
                "range_s": [round(e.range_s[0]), round(e.range_s[1])],
            }
            for e in p.estimates
        ],
        "note": PLAN_NOTE,
        "start_passed": p.start_passed,
        "points": [
            {
                "kind": x.kind,
                "distance_m": round(x.distance_m),
                "estimated_s": [round(v) for v in x.estimated_s],
                "estimated_range_s": [
                    [round(lo), round(hi)] for lo, hi in x.estimated_range_s
                ],
                "recorded": {
                    "provenance": "observed",
                    "moving_time_s": _round(x.recorded_moving_s, 0),
                    "elapsed_time_s": _round(x.recorded_elapsed_s, 0),
                },
                "offset_m": _round(x.offset_m, 0),
            }
            for x in p.points
        ],
        "points_note": PLAN_POINTS_NOTE if p.start_passed else PLAN_POINTS_NOTE_OFF,
    }


PLAN_NOTE = (
    "Estimated moving time of the plan (no breaks) next to the recorded moving "
    "time. The activity may have taken a different line or conditions than "
    "planned; the difference is what happened, not a judgement."
)


PLAN_POINTS_NOTE = msg(
    "Per timeline point: the estimated moving time from the plan's start "
    "(baseline, per estimate) and the recorded moving and elapsed time from "
    "where the activity passed the start to where it passed the point (its "
    "nearest point, the offset in metres). Points the activity did not pass "
    "have no recorded time."
)


PLAN_POINTS_NOTE_OFF = msg(
    "Per timeline point: the estimated moving time from the plan's start "
    "(baseline, per estimate) and the recorded moving and elapsed time from "
    "where the activity passed the start to where it passed the point (its "
    "nearest point, the offset in metres). Points the activity did not pass "
    "have no recorded time. The activity did not pass the plan's start: its "
    "recorded times count from the activity's own start."
)


def scenario_report(
    ref: dict[str, Any],
    result: ScenarioResult,
    observed: Sequence[ObservedTime],
    dem: DemProfileRecord | None = None,
    personal: PersonalAssumptions | None = None,
    start_s: float | None = None,
    daylight: DaylightClock | None = None,
) -> dict[str, Any]:
    """Scenario estimates with their assumptions, plus observed times. With
    ``start_s`` (seconds after midnight, Phase 15.8) the timeline carries
    estimated clock times."""
    a = result.assumptions
    spec = SCENARIO_METHODS[result.method]
    # Methods with their own published speeds (ADR-046) report no DIN speeds.
    speeds = spec.uses_din_speeds
    clocks = None if start_s is None else clock_times(result, start_s)
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "track": ref,
        "provenance": "estimated",
        "method": {
            "name": result.method,
            "version": result.method_version,
            "label": spec.label,
            "description": spec.description,
        },
        "analysis": {
            "algorithm_version": result.algorithm_version,
            "params_hash": result.params_hash,
        },
        "assumptions": {
            "source": str(a.source),
            "label": a.label,
            "horizontal_speed_m_h": a.horizontal_speed_m_h if speeds else None,
            "ascent_rate_m_h": a.ascent_rate_m_h if speeds else None,
            "descent_rate_m_h": a.descent_rate_m_h if speeds else None,
            "break_s": a.break_s,
            "delay_s": a.delay_s,
        },
        "inputs": {
            "provenance": "calculated",
            "distance_m": _round(result.inputs.distance_m, 1),
            "ascent_m": _round(result.inputs.ascent_m, 1),
            "descent_m": _round(result.inputs.descent_m, 1),
        },
        "scenarios": [
            {
                "label": s.label,
                "speed_multiplier": s.speed_multiplier,
                "estimated_duration_s": _round(s.estimated_duration_s, 0),
                "breakdown_s": {
                    "horizontal": _round(s.breakdown.horizontal_s, 0),
                    "vertical": _round(s.breakdown.vertical_s, 0),
                    "moving": _round(s.breakdown.moving_s, 0),
                    "break": _round(s.breakdown.break_s, 0),
                    "delay": _round(s.breakdown.delay_s, 0),
                },
            }
            for s in result.scenarios
        ],
        "observed": [
            {
                "provenance": "observed",
                "track_id": o.track_id,
                "name": o.name,
                "relation": str(o.relation),
                "moving_time_s": _round(o.moving_time_s, 0),
                "elapsed_time_s": _round(o.elapsed_time_s, 0),
                "implied_speed_multiplier": _round(o.implied_speed_multiplier, 3),
            }
            for o in observed
        ],
        "uncertainty_notes": list(result.uncertainty_notes),
        # Phase 14.1: moving time from the start to points of the route.
        "timeline": {
            "provenance": "estimated",
            "note": TIMELINE_NOTE,
            "start_time": None if start_s is None else format_clock(start_s),
            "clock_note": None if start_s is None else CLOCK_NOTE,
            "points": [
                {
                    "distance_m": round(p.distance_m, 0),
                    "elevation_m": _round(p.elevation_m, 0),
                    "kind": p.kind,
                    "moving_s": {
                        s.label: round(m, 0)
                        for s, m in zip(result.scenarios, p.moving_s, strict=True)
                    },
                    # Seconds after midnight of the start day (Phase 15.8).
                    "clock_s": None
                    if clocks is None
                    else {
                        s.label: round(c / 60) * 60
                        for s, c in zip(result.scenarios, clocks[i], strict=True)
                    },
                    # Daylight at that clock time (Phase 15.9).
                    "light": None
                    if clocks is None or daylight is None
                    else {
                        s.label: light_at(daylight, c)
                        for s, c in zip(result.scenarios, clocks[i], strict=True)
                    },
                }
                for i, p in enumerate(result.timeline)
            ],
        },
        "daylight": daylight_report(daylight),
        "heights": heights_report(result.heights),
        "elevation_series": elevation_series_report(dem),
        "personal": _personal_report(personal),
    }


def heights_report(h: HeightProfile | None) -> dict[str, Any] | None:
    """Phase 15.11: height bands and climbing stretches, estimated."""
    if h is None:
        return None
    p = h.params
    return {
        "provenance": "estimated",
        "band_m": p.band_m,
        "bands": [
            {
                "from_m": round(b.from_m),
                "to_m": round(b.to_m),
                "distance_m": round(b.distance_m),
                "moving_s": round(b.moving_s),
            }
            for b in h.bands
        ],
        "stretches": [
            {
                "start_distance_m": round(x.start_distance_m),
                "end_distance_m": round(x.end_distance_m),
                "from_elevation_m": _round(x.from_elevation_m, 0),
                "to_elevation_m": _round(x.to_elevation_m, 0),
                "ascent_m": round(x.ascent_m),
                "descent_m": round(x.descent_m),
                "moving_s": round(x.moving_s),
            }
            for x in h.stretches
        ],
        "params": {
            "stretch_drop_m": p.stretch_drop_m,
            "stretch_min_gain_m": p.stretch_min_gain_m,
            "stretch_count": p.stretch_count,
        },
        "note": msg(
            "Distance and estimated moving time (baseline scenario, no breaks) in "
            "each height band, from the elevation profile; a stretch of the "
            "profile that crosses a band edge is split in proportion. Climbing "
            "stretches: from a low point to a high point without a descent of "
            "more than {drop} m in between, the longest by estimated time. "
            "Elevation only: it says nothing about weather, snow, or conditions "
            "at that height.",
            drop=f"{p.stretch_drop_m:g}",
        ),
    }


DAYLIGHT_NOTE = (
    "Sunrise and sunset at the route's start for this date, in this "
    "computer's time zone, for a sea-level horizon: mountains can hide the "
    "sun earlier, and a summit sees it longer. Civil dusk: about when it "
    "gets too dark to see without a lamp in open terrain; earlier in a "
    "forest or a valley."
)


def daylight_report(d: DaylightClock | None) -> dict[str, Any] | None:
    """Phase 15.9: times only, never the place they were computed for."""
    if d is None:
        return None
    sign = "-" if d.utc_offset_s < 0 else "+"
    minutes = round(abs(d.utc_offset_s) / 60)
    return {
        "provenance": "calculated",
        "date": d.day.isoformat(),
        "utc_offset": f"{sign}{minutes // 60:02d}:{minutes % 60:02d}",
        "civil_dawn_s": _round(d.civil_dawn_s, 0),
        "sunrise_s": _round(d.sunrise_s, 0),
        "sunset_s": _round(d.sunset_s, 0),
        "civil_dusk_s": _round(d.civil_dusk_s, 0),
        "polar": d.polar,
        "note": DAYLIGHT_NOTE,
    }


CLOCK_NOTE = (
    "Clock times: the start time you gave plus the estimated time; breaks and "
    "delay are spread in proportion to the moving time, so the end includes "
    "them all. An estimate, not a schedule; daylight and conditions are yours "
    "to check."
)


TIMELINE_NOTE = (
    "Moving time from the start, by the same method and speeds as the "
    "scenarios, applied to the route up to each point. Breaks and delay are "
    "not placed along the route; add your own. Times are estimates, not a "
    "schedule to keep."
)
