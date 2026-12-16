"""Progress over many activities (Phase 11.3, ADR-026)."""

from collections.abc import Sequence
from typing import Any

from alpha.application.progress import ProgressView
from alpha.application.tracks import ProfilePreview
from alpha.domain.text import msg
from alpha.report.climbs import _climb_attempt
from alpha.report.common import REPORT_FORMAT_VERSION, _iso, _round

# --- progress (Phase 11.3, ADR-026) ---------------------------------------------------

PROGRESS_NOTES = (
    "Speed factor (observed): the DIN 33466 moving time at the standard speeds "
    "divided by your recorded moving time; above 1 is faster than the standard "
    "hiker. It compares activities on different routes, so terrain explains part "
    "of the differences.",
    "The band is your fitted personal factor and the 95 % range for one new "
    "hike (alpha baseline). ALPHA shows the points; it does not claim a trend "
    "over time.",
    "Fastest climb: net ascent over the time spent on the climb section, stops "
    "included.",
    "Months are calendar months of the start time in UTC.",
    "Seasons are meteorological (whole months; winter is December to February "
    "in the northern hemisphere, June to August in the southern one). "
    "Conditions and equipment are your own notes; ALPHA does not judge them.",
    "Same line: activities that each follow the other's line for at least the "
    "share shown, recognised by their shape (provisional thresholds). "
    "Calculated, not linked: your personal speeds still group routes by the "
    "linked plan.",
)


# Relative to the first activity of a same-line group (ADR-032).
_DIRECTION = {True: "same", False: "reversed", None: "unclear"}


def progress_report(view: ProgressView) -> dict[str, Any]:
    """Activities over time, monthly volume, repeated routes, and personal
    bests. Values are observed or calculated; only the band is fitted."""
    f = view.baseline.fit

    def interval(i: tuple[float, float] | None) -> list[float] | None:
        return None if i is None else [round(i[0], 3), round(i[1], 3)]

    def who(a: Any) -> dict[str, Any]:
        return {
            "track_id": a.track_id,
            "name": a.name,
            "started_at_utc": _iso(a.started_at_utc),
        }

    points = {a.track_id: a for a in view.points}
    notes = list(PROGRESS_NOTES)
    undated = sum(1 for a in view.points if a.started_at_utc is None)
    if undated:
        notes.append(
            msg(
                "{undated} activities have no start time: not in months.",
                undated=undated,
            )
        )
    if f.multiplier is None:
        notes.append(
            msg(
                "No band: the personal model is not fitted ({n_groups} of "
                "{min_groups} routes with effort '{effort}').",
                n_groups=f.n_groups,
                min_groups=f.min_groups,
                effort=view.baseline.baseline_params.effort,
            )
        )
    if not view.repeated:
        notes.append(
            "Repeated routes come from activities linked to the same planned "
            "route (Followed plan); none has two or more yet."
        )
    if view.climbs:
        notes.append(
            "Repeated climbs: uphill climb sections of different activities "
            "that run within 50 m of each other for at least 80 % of both; "
            "times on the climb only. Between walks by the same hiker, about "
            "0.91 to 1.10 times is day-to-day pace."
        )
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "synthetic_data": view.baseline.synthetic_data,
        "params": {
            "min_climb_gain_m": view.params.min_climb_gain_m,
            "same_line_min_share": view.route_group_params.min_share,
            "same_line_max_distance_m": view.route_group_params.max_distance_m,
        },
        "reference": f.reference.label,
        "fitted": {
            "status": str(f.status),
            "provenance": "fitted" if f.multiplier is not None else None,
            "effort": view.baseline.baseline_params.effort,
            "n_activities": f.n_activities,
            "n_routes": f.n_groups,
            "speed_multiplier": _round(f.multiplier, 3),
            "average_interval_95": interval(f.average_interval),
            "single_activity_interval_95": interval(f.single_interval),
        },
        "activities": [
            {
                **who(a),
                "effort": None if a.effort is None else str(a.effort),
                "route": a.route,
                "distance_m": round(a.distance_m, 1),
                "ascent_m": _round(a.ascent_m, 1),
                "moving_time_s": _round(a.moving_time_s, 0),
                "max_elevation_m": _round(a.max_elevation_m, 1),
                "speed_factor": _round(a.speed_factor, 3),
                "in_fit": a.in_fit,
                "season": None if a.season is None else str(a.season),
                "conditions": [str(c) for c in a.conditions],
                "equipment": [str(e) for e in a.equipment],
                "carried_kg": a.carried_kg,
            }
            for a in view.points
        ],
        "months": [
            {
                "month": m.period,
                "activities": m.activities,
                "distance_m": round(m.distance_m, 1),
                "ascent_m": _round(m.ascent_m, 1),
                "ascent_known": m.ascent_known,
                "moving_time_s": _round(m.moving_time_s, 0),
                "moving_known": m.moving_known,
            }
            for m in view.months
        ],
        "years": [
            {
                "year": y.period,
                "activities": y.activities,
                "distance_m": round(y.distance_m, 1),
                "ascent_m": _round(y.ascent_m, 1),
                "ascent_known": y.ascent_known,
                "moving_time_s": _round(y.moving_time_s, 0),
                "moving_known": y.moving_known,
            }
            for y in view.years
        ],
        "bests": [
            {
                "key": b.key,
                "value": round(b.value, 1),
                "unit": b.unit,
                "provenance": "observed",
                **who(b.point),
                "climb": None
                if b.climb is None
                else {
                    "start_distance_m": round(b.climb.start_distance_m, 1),
                    "end_distance_m": round(b.climb.end_distance_m, 1),
                    "gain_m": round(b.climb.gain_m, 1),
                    "elapsed_s": round(b.climb.elapsed_s, 0),
                },
            }
            for b in view.bests
        ],
        "repeated_routes": [
            {
                "route": r.route,
                "activities": [
                    {
                        **who(a),
                        "moving_time_s": _round(a.moving_time_s, 0),
                        "speed_factor": _round(a.speed_factor, 3),
                    }
                    for a in r.activities
                ],
            }
            for r in view.repeated
        ],
        "repeated_climbs": [
            {
                "provenance": "calculated",
                "min_share": round(g.min_score, 3),
                "attempts": [
                    {**who(points[a.track_id]), **_climb_attempt(a)} for a in g.attempts
                ],
            }
            for g in view.climbs
        ],
        "same_line_routes": [
            {
                "provenance": "calculated",
                "min_share": round(g.min_score, 3),
                "activities": [
                    {
                        **who(points[m.track_id]),
                        "direction": _DIRECTION[m.same_direction],
                        "route": points[m.track_id].route,
                        "moving_time_s": _round(points[m.track_id].moving_time_s, 0),
                        "speed_factor": _round(points[m.track_id].speed_factor, 3),
                    }
                    for m in g.members
                ],
            }
            for g in view.same_line
        ],
        "left_out": [
            {"track_id": x.track_id, "name": x.name, "reason": x.reason}
            for x in view.left_out
        ],
        "notes": notes,
    }


def previews_report(
    previews: Sequence[ProfilePreview], points: int, elevation: str
) -> dict[str, Any]:
    """Small profiles for the track list: elevation at evenly spaced
    distances (calculated from each track's profile). No coordinates."""
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "elevation": elevation,
        "points": points,
        "tracks": [
            {
                "track_id": pv.track_id,
                "distance_m": _round(pv.distance_m, 1),
                "elevation_m": None if pv.elevation_m is None else list(pv.elevation_m),
            }
            for pv in previews
        ],
    }
