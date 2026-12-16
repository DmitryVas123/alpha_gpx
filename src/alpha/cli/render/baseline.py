"""Plain text for the personal speed baseline."""

from typing import TextIO

from alpha.application.baseline import BaselineView
from alpha.cli.render.common import hm, km, m
from alpha.domain.scenarios import (
    DinAssumptions,
)
from alpha.modelling import Validation
from alpha.report import (
    CONTEXT_NOTE,
    CONTEXT_PARAMS,
)

# --- personal baseline (Phase 7) -----------------------------------------------------


def _pct(value: float | None) -> str:
    return "-" if value is None else f"{value * 100:+.0f} %"


def baseline(v: BaselineView, out: TextIO) -> None:
    f, s = v.fit, v.split
    ref = f.reference
    print(
        f"Personal speeds on DIN 33466 (reference: {ref.label}, "
        f"{ref.horizontal_speed_m_h / 1000:g} km/h, {ref.ascent_rate_m_h:g} m/h up, "
        f"{ref.descent_rate_m_h:g} m/h down)",
        file=out,
    )
    print(f"Elevation: {v.params.elevation}", file=out)
    print(file=out)
    split_by_track = {r.sample.track_id: r for r in s.samples}
    if f.samples:
        print(
            f"  {'ID':>4}  {'DATE':<11}{'DIST':>9}{'ASCENT':>8}{'MOVING':>9}"
            f"{'DIN STD':>9}{'V/H':>6}{'x OBS.':>8}{'LOO 1':>8}{'LOO 2':>8}  NAME",
            file=out,
        )
    for r in f.samples:
        x = r.sample
        sp = split_by_track[x.track_id]
        date = x.started_at_utc.strftime("%Y-%m-%d") if x.started_at_utc else "-"
        print(
            f"  {x.track_id:>4}  {date:<11}{km(x.distance_m):>9}{m(x.ascent_m):>8}"
            f"{hm(x.moving_time_s):>9}{hm(r.reference_moving_s):>9}"
            f"{sp.reference_vertical_s / sp.reference_horizontal_s:>6.2f}"
            f"{r.implied_multiplier:>8.2f}{_pct(r.error_ratio):>8}"
            f"{_pct(sp.error_ratio):>8}  {x.name or '(unnamed)'}",
            file=out,
        )
    for e in v.excluded:
        print(f"  #{e.track_id} not used: {e.reason}", file=out)
    print(file=out)
    for t in v.trends:
        verdict = (
            "trends with it: DIN may not describe how you"
            + (" climb" if t.against == "steepness" else " pace long hikes")
            if t.flagged
            else "no clear trend"
        )
        print(
            f"  Your factor against route {t.against}: Spearman rho "
            f"{t.spearman_rho:+.2f} on {t.n_routes} routes (flagged above "
            f"{t.threshold:.2f}): {verdict}.",
            file=out,
        )
    if v.trends:
        print(file=out)
    print(
        "  V/H = vertical / horizontal time at the reference speeds; x OBS. = DIN "
        "standard moving time / your moving time (observed).",
        file=out,
    )
    print(
        "  LOO 1 / LOO 2 = error of the predicted moving time with that route left "
        "out: model 1 (one multiplier) / model 2 (flat and vertical).",
        file=out,
    )

    print(file=out)
    print("Model 1: one speed multiplier", file=out)
    if f.multiplier is None:
        print(
            f"  Not enough data: {f.n_groups} of {f.min_groups} distinct routes "
            f"({f.n_activities} activities). Nothing is fitted yet.",
            file=out,
        )
    else:
        assert f.average_interval and f.single_interval and f.validation
        assert f.assumptions
        lo, hi = f.average_interval
        slo, shi = f.single_interval
        print(
            f"  Fitted ({f.n_activities} activities, {f.n_groups} routes): "
            f"x{f.multiplier:.2f}; average x{lo:.2f}..x{hi:.2f}, one new hike "
            f"x{slo:.2f}..x{shi:.2f} (95 %)",
            file=out,
        )
        print(f"  = {_speeds(f.assumptions)} (source: fitted)", file=out)
        print(f"  {_validation(f.validation)}", file=out)

    print(file=out)
    print("Model 2: flat and vertical factors", file=out)
    if s.horizontal_factor is None:
        print(
            f"  {str(s.status).capitalize()}: {s.reason}. Nothing is fitted yet.",
            file=out,
        )
    else:
        assert s.horizontal_interval and s.vertical_interval and s.validation
        assert s.vertical_factor is not None and s.assumptions
        hlo, hhi = s.horizontal_interval
        vlo, vhi = s.vertical_interval
        print(
            f"  Fitted ({s.n_activities} activities, {s.n_groups} routes): "
            f"flat x{s.horizontal_factor:.2f} ({hlo:.2f}..{hhi:.2f}), "
            f"vertical x{s.vertical_factor:.2f} ({vlo:.2f}..{vhi:.2f}) (95 %)",
            file=out,
        )
        print(f"  = {_speeds(s.assumptions)} (source: fitted)", file=out)
        print(f"  {_validation(s.validation)}", file=out)
    if s.ratio_range is not None:
        print(
            f"  Route mix: V/H varies by x{s.ratio_range:.2f} across routes "
            f"(needs x{s.min_ratio_range:g} to separate flat from vertical).",
            file=out,
        )
    _effort(v, out)
    if f.validation and s.validation:
        better = (
            "model 2"
            if s.validation.median_abs_error < f.validation.median_abs_error
            else "model 1"
        )
        print(file=out)
        print(
            f"Comparison on the same activities: median error model 1 "
            f"{f.validation.median_abs_error:.0%}, model 2 "
            f"{s.validation.median_abs_error:.0%}; {better} predicts better.",
            file=out,
        )
    _context(v, out)
    _methods(v, out)


def _methods(v: BaselineView, out: TextIO) -> None:
    """The published duration methods on the fitted activities (Phase 19.3)."""
    c = v.methods
    if c is None or not c.methods:
        return
    print(file=out)
    print(
        "Published methods on your hikes ("
        f"{_plural(c.n_activities, 'activity', 'activities')}, "
        f"{_plural(c.n_groups, 'route', 'routes')})",
        file=out,
    )
    print(
        f"  {'METHOD':<36}{'AS PUBLISHED':>14}{'FACTOR':>9}{'LOO ERROR':>11}",
        file=out,
    )
    for x in c.methods:
        factor = "-" if x.multiplier is None else f"x{x.multiplier:.2f}"
        loo = "-" if x.validation is None else f"{x.validation.median_abs_error:.0%}"
        mark = "  lowest" if x.method in c.lowest else ""
        print(
            f"  {x.label:<36}{x.published_median_error:>+14.0%}{factor:>9}"
            f"{loo:>11}{mark}",
            file=out,
        )
    for e in v.methods_left_out:
        print(f"  #{e.track_id} not compared: {e.reason}", file=out)
    print(
        "  AS PUBLISHED = median of the method's moving time / yours - 1 "
        "(+ = the method gives more time); FACTOR = your speed on the method; "
        "LOO ERROR = median error with that route left out.",
        file=out,
    )
    if c.lowest:
        tie = f"{v.baseline_params.method_tie_error:.0%}"
        print(
            '  "lowest" describes these hikes only'
            + (f"; errors within {tie} count as equal." if len(c.lowest) > 1 else "."),
            file=out,
        )
    else:
        print(
            f"  Not enough data to validate: {c.n_groups} of {c.min_groups} "
            "distinct routes. No method is named as the lowest.",
            file=out,
        )


def _context(v: BaselineView, out: TextIO) -> None:
    """Context factors from the user's notes (ADR-030)."""
    c = v.context
    if c is None or not c.factors:
        return
    p = CONTEXT_PARAMS
    print(file=out)
    print(
        "Context factors (your notes; pace with / without, other notes equal)",
        file=out,
    )
    for x in c.factors:
        label = x.note.split(":", 1)[-1].replace("_", " ")
        counts = f"{_plural(x.n_with, 'activity', 'activities')} on " + _plural(
            x.n_with_routes, "route", "routes"
        )
        if x.factor is not None and x.interval is not None:
            lo, hi = x.interval
            print(
                f"  {label:<14}x{x.factor:.2f} ({lo:.2f}..{hi:.2f}, 95 %); {counts}",
                file=out,
            )
        elif x.overlaps_with:
            others = ", ".join(
                o.split(":", 1)[-1].replace("_", " ") for o in x.overlaps_with
            )
            print(
                f"  {label:<14}not identifiable: nearly always together with "
                f"{others}; {counts}",
                file=out,
            )
        else:
            print(
                f"  {label:<14}not enough data: {counts} (needs {p.min_with} "
                f"activities on {p.min_with_routes} routes, and "
                f"{p.min_without_routes} routes without it)",
                file=out,
            )
    if c.validation is not None:
        print(
            f"  Leave-one-route-out median error {c.validation.median_abs_error:.0%} "
            f"with the factors, {c.validation.median_abs_error_without:.0%} without.",
            file=out,
        )
    print(f"  {CONTEXT_NOTE}", file=out)


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _speeds(a: DinAssumptions) -> str:
    return (
        f"{a.horizontal_speed_m_h / 1000:.1f} km/h, {a.ascent_rate_m_h:.0f} m/h up, "
        f"{a.descent_rate_m_h:.0f} m/h down"
    )


def _validation(v: Validation) -> str:
    return (
        f"Leave-one-route-out error of the moving time: median "
        f"{v.median_abs_error:.0%}, max {v.max_abs_error:.0%} ({v.folds} folds)"
    )


def _effort(v: BaselineView, out: TextIO) -> None:
    if not v.effort_groups:
        return
    print(file=out)
    print(
        f"Effort (your annotation; models fitted on '{v.baseline_params.effort}')",
        file=out,
    )
    for g in v.effort_groups:
        print(
            f"  {g.effort or 'not stated'!s:<12}{g.n_activities:>3} activities, "
            f"observed x{g.mean_implied_multiplier:.2f} vs DIN standard",
            file=out,
        )
    print(
        "  Observed averages only: the efforts may also differ in terrain.",
        file=out,
    )
    for p in v.outside_effort:
        x = p.sample
        parts = []
        if p.vs_multiplier is not None:
            parts.append(f"model 1 {_pct(p.vs_multiplier - 1)}")
        if p.vs_split is not None:
            parts.append(f"model 2 {_pct(p.vs_split - 1)}")
        compared = (
            "faster(+)/slower(-) than predicted: " + ", ".join(parts)
            if parts
            else "no fitted model to compare with yet"
        )
        print(
            f"  #{x.track_id} {x.name or '(unnamed)'} [{x.effort or 'not stated'}]: "
            f"{compared}",
            file=out,
        )
