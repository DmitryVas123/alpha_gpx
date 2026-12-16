"""Plain text for suggested plans and activities."""

from typing import TextIO

from alpha.application.plans import ActivitySuggestions, PlanSuggestions


def plan_suggestions(v: PlanSuggestions, out: TextIO) -> None:
    p = v.params
    if not v.suggestions:
        print(
            f"No stored plan follows activity #{v.track_id} (compared "
            f"{v.plans_compared} planned routes; both ways at least "
            f"{p.min_share:.0%} within {p.max_distance_m:g} m).",
            file=out,
        )
        return
    print(f"Activity #{v.track_id} seems to have followed:", file=out)
    for s in v.suggestions:
        note = "  (already linked)" if s.linked else ""
        print(
            f"  plan #{s.plan_id} {s.name or '(unnamed)'}: {s.activity_on_plan:.0%} "
            f"of the activity on it, {s.plan_walked:.0%} of the plan walked{note}",
            file=out,
        )
    best = v.suggestions[0]
    if not best.linked:
        print(
            f"Link it with: alpha edit {v.track_id} --planned-track {best.plan_id}",
            file=out,
        )


def activity_suggestions(v: ActivitySuggestions, out: TextIO) -> None:
    p = v.params
    if not v.suggestions:
        print(
            f"No stored activity follows plan #{v.plan_id} (compared "
            f"{v.activities_compared} activities; both ways at least "
            f"{p.min_share:.0%} within {p.max_distance_m:g} m).",
            file=out,
        )
        return
    print(f"Activities that seem to have followed plan #{v.plan_id}:", file=out)
    for s in v.suggestions:
        date = "undated" if s.started_at_utc is None else f"{s.started_at_utc:%Y-%m-%d}"
        if s.linked_plan_id == v.plan_id:
            note = "  (already linked)"
        elif s.linked_plan_id is not None:
            note = f"  (linked to plan #{s.linked_plan_id})"
        else:
            note = ""
        print(
            f"  #{s.track_id} {s.name or '(unnamed)'} ({date}): "
            f"{s.activity_on_plan:.0%} of the activity on the plan, "
            f"{s.plan_walked:.0%} of the plan walked{note}",
            file=out,
        )
    if any(s.linked_plan_id is None for s in v.suggestions):
        print(
            f"Link one with: alpha edit ID --planned-track {v.plan_id}",
            file=out,
        )
