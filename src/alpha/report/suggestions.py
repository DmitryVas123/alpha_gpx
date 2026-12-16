"""Suggested plans and activities (Phase 13.3)."""

from typing import Any

from alpha.application.plans import ActivitySuggestions, PlanSuggestions
from alpha.report.common import REPORT_FORMAT_VERSION, _iso
from alpha.report.progress import _DIRECTION

# --- suggested plan (Phase 13.3) ------------------------------------------------


def plan_suggestions_report(v: PlanSuggestions) -> dict[str, Any]:
    """Plans the activity seems to have followed; shares, no coordinates."""
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "track_id": v.track_id,
        "linked_plan_id": v.linked_plan_id,
        "plans_compared": v.plans_compared,
        "provenance": "calculated",
        "params": {
            "max_distance_m": v.params.max_distance_m,
            "sample_spacing_m": v.params.sample_spacing_m,
            "min_share": v.params.min_share,
        },
        "suggestions": [
            {
                "plan_id": s.plan_id,
                "name": s.name,
                "activity_on_plan": round(s.activity_on_plan, 3),
                "plan_walked": round(s.plan_walked, 3),
                "linked": s.linked,
            }
            for s in v.suggestions
        ],
    }


def activity_suggestions_report(v: ActivitySuggestions) -> dict[str, Any]:
    """Activities that seem to have followed the plan (Phase 15.4); shares,
    no coordinates."""
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "plan_id": v.plan_id,
        "activities_compared": v.activities_compared,
        "provenance": "calculated",
        "params": {
            "max_distance_m": v.params.max_distance_m,
            "sample_spacing_m": v.params.sample_spacing_m,
            "min_share": v.params.min_share,
        },
        "suggestions": [
            {
                "track_id": s.track_id,
                "name": s.name,
                "started_at_utc": _iso(s.started_at_utc),
                "activity_on_plan": round(s.activity_on_plan, 3),
                "plan_walked": round(s.plan_walked, 3),
                "linked_plan_id": s.linked_plan_id,
                "direction": _DIRECTION[s.same_direction],
            }
            for s in v.suggestions
        ],
    }
