"""Trips of several days (Phase 17.3, ADR-042)."""

import dataclasses
from collections.abc import Sequence
from typing import Any

from alpha.application.relief import ReliefInfo
from alpha.application.trips import Total, TripDayView, TripTotals, TripView
from alpha.domain.daylight import light_at
from alpha.domain.scenarios import (
    format_clock,
)
from alpha.persistence import TrackRecord, TripRecord
from alpha.report.baseline import _extrapolation_report, _personal_report
from alpha.report.common import (
    REPORT_FORMAT_VERSION,
    _iso,
    _round,
    elevation_series_report,
)
from alpha.report.scenarios import daylight_report

# --- trips (Phase 17.3, ADR-042) ------------------------------------------------------

TRIP_NOTES = (
    "Each day is estimated on its own, with the same assumptions: tiredness "
    "or recovery from earlier days is not in the estimate.",
    "Day n is on the trip's first date plus n - 1 days; without a first date "
    "there are no dates and no daylight.",
    "Totals add up the days that have the value and say how many days they cover.",
    "Estimates are not schedules: daylight, weather, and conditions are yours "
    "to check.",
)


def _track_ref(r: TrackRecord | None) -> dict[str, Any] | None:
    return None if r is None else {"track_id": r.id, "name": r.name}


def _trip_estimate(d: TripDayView) -> dict[str, Any] | None:
    if d.estimate is None:
        return None
    result = d.estimate.result
    i = result.inputs
    durations = {s.label: s.estimated_duration_s for s in result.scenarios}
    end = (
        None
        if d.start_s is None
        else {label: d.start_s + s for label, s in durations.items()}
    )
    personal = d.estimate.personal
    return {
        "provenance": "estimated",
        "distance_m": _round(i.distance_m, 1),
        "ascent_m": _round(i.ascent_m, 1),
        "descent_m": _round(i.descent_m, 1),
        "moving_s": {
            s.label: _round(s.breakdown.moving_s, 0) for s in result.scenarios
        },
        "duration_s": {label: _round(s, 0) for label, s in durations.items()},
        "end_clock_s": None
        if end is None
        else {label: _round(s, 0) for label, s in end.items()},
        "end_light": None
        if end is None or d.daylight is None
        else {label: light_at(d.daylight, s) for label, s in end.items()},
        "elevation_series": elevation_series_report(d.estimate.dem),
        "extrapolation": None
        if personal is None
        else _extrapolation_report(personal.extrapolation),
        "uncertainty_notes": list(result.uncertainty_notes),
    }


def _trip_recorded(d: TripDayView) -> dict[str, Any] | None:
    s = d.recorded
    if s is None or d.activity is None:
        return None
    return {
        "provenance": "observed",
        "started_at_utc": _iso(d.activity.started_at_utc),
        "distance_m": _round(s.distance_m, 1),
        "ascent_m": _round(s.ascent_m, 1),
        "descent_m": _round(s.descent_m, 1),
        "moving_time_s": _round(s.moving_time_s, 0),
        "elapsed_time_s": _round(s.elapsed_time_s, 0),
    }


def _total_report(t: Total, decimals: int) -> dict[str, Any]:
    return {"value": _round(t.value, decimals), "days": t.days}


def _trip_totals(t: TripTotals, days: int) -> dict[str, Any]:
    return {
        "days": days,
        "estimated": {
            "provenance": "estimated",
            "days": t.estimated_days,
            "distance_m": _total_report(t.distance_m, 1),
            "ascent_m": _total_report(t.ascent_m, 1),
            "descent_m": _total_report(t.descent_m, 1),
            "moving_s": {k: _round(v, 0) for k, v in t.moving_s.items()},
            "duration_s": {k: _round(v, 0) for k, v in t.duration_s.items()},
        },
        "recorded": {
            "provenance": "observed",
            "days": t.recorded_days,
            "distance_m": _total_report(t.recorded_distance_m, 1),
            "ascent_m": _total_report(t.recorded_ascent_m, 1),
            "descent_m": _total_report(t.recorded_descent_m, 1),
            "moving_time_s": _total_report(t.recorded_moving_s, 0),
            "elapsed_time_s": _total_report(t.recorded_elapsed_s, 0),
        },
    }


def trip_ref(trip: TripRecord) -> dict[str, Any]:
    return {
        "id": trip.id,
        "name": trip.name,
        "first_date": None if trip.first_date is None else trip.first_date.isoformat(),
        "days": len(trip.days),
        "created_at_utc": _iso(trip.created_at_utc),
    }


def trips_report(trips: Sequence[TripRecord]) -> dict[str, Any]:
    """``alpha trip list --json`` and ``GET /trips``."""
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "trips": [
            {
                **trip_ref(t),
                "day_tracks": [
                    {
                        "position": d.position,
                        "planned_track_id": d.planned_track_id,
                        "activity_track_id": d.activity_track_id,
                    }
                    for d in t.days
                ],
            }
            for t in trips
        ],
    }


def trip_report(view: TripView) -> dict[str, Any]:
    """``alpha trip show ID --json`` and ``GET /trips/{id}``."""
    first = next((d.estimate for d in view.days if d.estimate is not None), None)
    a = None if first is None else first.result.assumptions
    personal = view.personal
    if personal is not None:
        personal = dataclasses.replace(personal, extrapolation=None)  # per day
    days = []
    for d in view.days:
        days.append(
            {
                "position": d.position,
                "date": None if d.date is None else d.date.isoformat(),
                "start_time": None if d.start_s is None else format_clock(d.start_s),
                "start_s": _round(d.start_s, 0),
                "plan": _track_ref(d.plan),
                "estimate": _trip_estimate(d),
                "estimate_problem": d.estimate_problem,
                "daylight": daylight_report(d.daylight),
                "activity": _track_ref(d.activity),
                "recorded": _trip_recorded(d),
                "recorded_problem": d.recorded_problem,
                "follows_plan": d.follows_plan,
                "recorded_minus_estimate_s": _round(d.recorded_minus_estimate_s, 0),
            }
        )
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "trip": trip_ref(view.trip),
        "elevation": view.params.elevation,
        "assumptions": None
        if a is None
        else {
            "source": str(a.source),
            "label": a.label,
            "horizontal_speed_m_h": a.horizontal_speed_m_h,
            "ascent_rate_m_h": a.ascent_rate_m_h,
            "descent_rate_m_h": a.descent_rate_m_h,
        },
        "personal": _personal_report(personal),
        "days": days,
        "totals": _trip_totals(view.totals, len(view.days)),
        "notes": list(TRIP_NOTES),
    }


def relief_report(info: ReliefInfo) -> dict[str, Any]:
    """``GET /map/relief`` (Phase 18.4, ADR-044): which stored DEM datasets
    the map's relief is drawn from; no coordinates."""
    return {
        "dataset": info.dataset,
        "stored": list(info.stored),
        "attribution": info.attribution,
        "minzoom": info.minzoom,
        "maxzoom": info.maxzoom,
    }
