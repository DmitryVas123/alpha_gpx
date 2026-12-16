"""The personal speed baseline: both models, duration methods, context factors,
personal assumptions.
"""

from collections.abc import Callable
from typing import Any

from alpha.application.baseline import BaselineView, PersonalAssumptions
from alpha.domain.analysis import (
    ALGORITHM_VERSION,
    params_hash,
)
from alpha.domain.scenarios import (
    DinAssumptions,
)
from alpha.domain.text import msg
from alpha.modelling import (
    ContextFit,
    ContextParams,
    Extrapolation,
    SampleResult,
    Validation,
)
from alpha.report.common import REPORT_FORMAT_VERSION, _iso, _round


def baseline_report(view: BaselineView) -> dict[str, Any]:
    """Personal speed models on DIN 33466 (ADR-016, ADR-017). Per-activity
    ratios are observed; factors, intervals, and errors are fitted."""
    f, s, bp = view.fit, view.split, view.baseline_params
    ref = f.reference

    def interval(i: tuple[float, float] | None) -> list[float] | None:
        return None if i is None else [round(i[0], 3), round(i[1], 3)]

    def assumptions(a: DinAssumptions | None) -> dict[str, Any] | None:
        if a is None:
            return None
        return {
            "source": str(a.source),
            "label": a.label,
            "horizontal_speed_m_h": round(a.horizontal_speed_m_h, 1),
            "ascent_rate_m_h": round(a.ascent_rate_m_h, 1),
            "descent_rate_m_h": round(a.descent_rate_m_h, 1),
        }

    def validation(v: Validation | None) -> dict[str, Any] | None:
        if v is None:
            return None
        return {
            "method": "leave one route out",
            "folds": v.folds,
            "median_abs_error": round(v.median_abs_error, 4),
            "max_abs_error": round(v.max_abs_error, 4),
        }

    multiplier = {
        "status": str(f.status),
        "min_routes": f.min_groups,
        "provenance": "fitted" if f.multiplier is not None else None,
        "speed_multiplier": _round(f.multiplier, 3),
        "spread_log": _round(f.spread, 4),
        "average_interval_95": interval(f.average_interval),
        "single_activity_interval_95": interval(f.single_interval),
        "assumptions": assumptions(f.assumptions),
        "validation": validation(f.validation),
    }
    split = {
        "status": str(s.status),
        "reason": s.reason,
        "min_routes": s.min_groups,
        "ratio_range": _round(s.ratio_range, 3),
        "min_ratio_range": s.min_ratio_range,
        "provenance": "fitted" if s.horizontal_factor is not None else None,
        "horizontal_factor": _round(s.horizontal_factor, 3),
        "vertical_factor": _round(s.vertical_factor, 3),
        "horizontal_interval_95": interval(s.horizontal_interval),
        "vertical_interval_95": interval(s.vertical_interval),
        "residual_spread_log": _round(s.residual_spread, 4),
        "assumptions": assumptions(s.assumptions),
        "validation": validation(s.validation),
    }
    split_by_track = {r.sample.track_id: r for r in s.samples}

    def activity(r: SampleResult) -> dict[str, Any]:
        x = r.sample
        sp = split_by_track[x.track_id]
        return {
            "track_id": x.track_id,
            "name": x.name,
            "route": x.group,
            "started_at_utc": _iso(x.started_at_utc),
            "distance_m": _round(x.distance_m, 1),
            "ascent_m": _round(x.ascent_m, 1),
            "descent_m": _round(x.descent_m, 1),
            "moving_time_s": _round(x.moving_time_s, 0),
            "effort": str(x.effort) if x.effort else None,
            "reference_moving_s": _round(r.reference_moving_s, 0),
            "vertical_horizontal_ratio": _round(
                sp.reference_vertical_s / sp.reference_horizontal_s, 3
            ),
            "implied_speed_multiplier": round(r.implied_multiplier, 3),
            "loo_error_multiplier": _round(r.error_ratio, 4),
            "loo_error_split": _round(sp.error_ratio, 4),
        }

    return {
        "format_version": REPORT_FORMAT_VERSION,
        "method": "din33466",
        "elevation": view.params.elevation,
        "analysis": {
            "algorithm_version": ALGORITHM_VERSION,
            "params_hash": params_hash(view.params),
        },
        "reference": {
            "label": ref.label,
            "horizontal_speed_m_h": ref.horizontal_speed_m_h,
            "ascent_rate_m_h": ref.ascent_rate_m_h,
            "descent_rate_m_h": ref.descent_rate_m_h,
        },
        "requirements": {
            "min_moving_s": bp.min_moving_s,
            "activity_types": list(bp.activity_types),
        },
        "n_activities": f.n_activities,
        "n_routes": f.n_groups,
        # Generated activities among the fitted ones (synthetic profile, ADR-021).
        "synthetic_data": view.synthetic_data,
        "synthetic_track_ids": list(view.synthetic_track_ids),
        "models": {"multiplier": multiplier, "split": split},
        # Does the per-route factor trend with the route? (ADR-024)
        "diagnostics": {
            "trends": [
                {
                    "against": t.against,
                    "provenance": "calculated",
                    "spearman_rho": round(t.spearman_rho, 3),
                    "threshold": round(t.threshold, 3),
                    "n_routes": t.n_routes,
                    "flagged": t.flagged,
                }
                for t in view.trends
            ],
        },
        "effort": {
            "fitted_on": bp.effort,
            "included": [str(e) if e else "not stated" for e in bp.efforts],
            "observed_by_effort": [
                {
                    "effort": str(g.effort) if g.effort else "not stated",
                    "n_activities": g.n_activities,
                    "provenance": "observed",
                    "mean_implied_multiplier": round(g.mean_implied_multiplier, 3),
                }
                for g in view.effort_groups
            ],
            "outside_fit": [
                {
                    "track_id": p.sample.track_id,
                    "name": p.sample.name,
                    "effort": str(p.sample.effort) if p.sample.effort else None,
                    "pace_vs_multiplier": _round(p.vs_multiplier, 3),
                    "pace_vs_split": _round(p.vs_split, 3),
                }
                for p in view.outside_effort
            ],
        },
        "context_factors": _context_report(view.context),
        "duration_methods": _methods_report(view, validation),
        "activities": [activity(r) for r in f.samples],
        "excluded": [
            {"track_id": e.track_id, "name": e.name, "reason": e.reason}
            for e in view.excluded
        ],
    }


METHODS_NOTE = msg(
    "Each published method's moving time against your recorded moving time, "
    "on the activities of the personal fit. With a personal factor, each method "
    "was validated by leaving one route out at a time. The errors describe "
    "these hikes only."
)


def _methods_report(
    view: BaselineView, validation: Callable[[Validation | None], Any]
) -> dict[str, Any] | None:
    c = view.methods
    if c is None:
        return None
    return {
        "status": str(c.status),
        "min_routes": c.min_groups,
        "n_activities": c.n_activities,
        "n_routes": c.n_groups,
        "tie_error": view.baseline_params.method_tie_error,
        "note": METHODS_NOTE,
        "methods": [
            {
                "method": m.method,
                "label": m.label,
                "published": {
                    "provenance": "observed",
                    "median_error": round(m.published_median_error, 4),
                    "median_abs_error": round(m.published_median_abs_error, 4),
                },
                "with_factor": None
                if m.multiplier is None or m.validation is None
                else {
                    "provenance": "fitted",
                    "speed_multiplier": round(m.multiplier, 3),
                    "validation": validation(m.validation),
                },
            }
            for m in c.methods
        ],
        "lowest": list(c.lowest),
        "left_out": [
            {"track_id": e.track_id, "name": e.name, "reason": e.reason}
            for e in view.methods_left_out
        ],
    }


CONTEXT_PARAMS = ContextParams()  # the gates personal_baseline uses


CONTEXT_NOTE = msg(
    "A context factor compares the pace of your fitted activities with and "
    "without a note, other notes held equal: 0.85 means 15 % slower with it. "
    "It describes what went together, not a cause, and is not used in "
    "scenarios. Notes on only some of the activities that had a condition "
    "make the factor look weaker than it is."
)


def _context_report(c: ContextFit | None) -> dict[str, Any] | None:
    """Context factors (Phase 12.4, ADR-030): fitted from the user's notes."""
    if c is None:
        return None

    def interval(i: tuple[float, float] | None) -> list[float] | None:
        return None if i is None else [round(i[0], 3), round(i[1], 3)]

    v = c.validation
    return {
        "status": str(c.status),
        "provenance": "fitted",
        "n_activities": c.n_activities,
        "n_routes": c.n_routes,
        "requirements": {
            "min_with": CONTEXT_PARAMS.min_with,
            "min_with_routes": CONTEXT_PARAMS.min_with_routes,
            "min_without_routes": CONTEXT_PARAMS.min_without_routes,
            "max_overlap": CONTEXT_PARAMS.max_overlap,
        },
        "multiplier_without_notes": _round(c.multiplier, 3),
        "factors": [
            {
                "note": x.note,
                "status": str(x.status),
                "n_with": x.n_with,
                "n_with_routes": x.n_with_routes,
                "n_without_routes": x.n_without_routes,
                "factor": _round(x.factor, 3),
                "interval_95": interval(x.interval),
                "overlaps_with": list(x.overlaps_with),
            }
            for x in c.factors
        ],
        "validation": None
        if v is None
        else {
            "folds": v.folds,
            "median_abs_error": round(v.median_abs_error, 4),
            "median_abs_error_without_notes": round(v.median_abs_error_without, 4),
        },
        "note": CONTEXT_NOTE,
    }


def _personal_report(p: PersonalAssumptions | None) -> dict[str, Any] | None:
    """What fitted assumptions rest on (ADR-019); null for preset/user ones."""
    if p is None:
        return None
    return {
        "provenance": "fitted",
        "model": p.model,
        "n_activities": p.n_activities,
        "n_routes": p.n_routes,
        "effort": p.effort,
        "loo_median_abs_error": round(p.median_abs_error, 4),
        "range_multipliers": [round(k, 4) for k in p.range_multipliers],
        "range_meaning": "95 % range for a single new hike (own variation)",
        "synthetic_data": p.synthetic_data,
        "extrapolation": _extrapolation_report(p.extrapolation),
    }


def _extrapolation_report(e: Extrapolation | None) -> dict[str, Any] | None:
    """The route against the fitted routes (ADR-024); calculated."""
    if e is None:
        return None
    return {
        "provenance": "calculated",
        "route_vertical_horizontal_ratio": round(e.route_ratio, 3),
        "max_fitted_vertical_horizontal_ratio": round(e.max_fitted_ratio, 3),
        "route_reference_moving_s": round(e.route_reference_s, 0),
        "max_fitted_reference_moving_s": round(e.max_fitted_reference_s, 0),
        "length_factor": e.length_factor,
        "steeper_than_fitted": e.steeper_than_fitted,
        "longer_than_fitted": e.longer_than_fitted,
    }
