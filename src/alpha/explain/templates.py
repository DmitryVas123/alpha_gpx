"""Deterministic explanations from ALPHA reports (ADR-020).

Each topic turns one JSON report into a ``FactSet`` and a list of
statements. Every statement names the facts it uses. The text never states
a value that is not a fact, and never says anything about safety, weather,
snow, route conditions, or whether to go. These templates are the complete
explanation without a language model, and the draft and fallback with one.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from alpha.domain.text import Text, listed, msg
from alpha.explain.facts import FactSet, Provenance, Unit


@dataclass(frozen=True)
class Statement:
    text: str
    facts: tuple[str, ...]  # keys of the facts the text uses
    # A qualification the reader must not miss (what a number does and does
    # not mean). Never reworded by a model: always shown verbatim.
    caveat: bool = False


Draft = tuple[FactSet, tuple[Statement, ...]]

# Shown after every explanation, outside anything a model writes.
BOUNDARY = msg(
    "ALPHA explains its own calculations only. Real hiking time also depends "
    "on things ALPHA does not know, such as the conditions on the day, and "
    "ALPHA does not judge whether a route is safe."
)


def _say(text: str, *keys: str | None) -> Statement:
    return Statement(text, tuple(k for k in keys if k))


def _caveat(text: str) -> Statement:
    return Statement(text, (), caveat=True)


# ADR-024: where the personal speeds are least reliable. Fixed text, no
# numbers (the numbers are in the report), never sent to a model.
STEEPER_CAVEAT = msg(
    "This route is steeper than every route your speeds were fitted on, so "
    "the estimate extrapolates; if steep ground costs you time differently "
    "than DIN 33466 assumes, the error is largest here."
)
LONGER_CAVEAT = msg(
    "This route is much longer than every route your speeds were fitted on; "
    "a slower pace late in a long hike is not part of the model."
)
TREND_CAVEATS = {
    "steepness": msg(
        "Across your routes, your speed factor changes with how steep the "
        "route is, so DIN 33466's way of combining distance and climbing may "
        "not describe you; estimates for routes unlike yours are less certain."
    ),
    "length": msg(
        "Across your routes, your speed factor changes with how long the route "
        "is, which a constant pace cannot describe; estimates for much shorter "
        "or longer routes are less certain."
    ),
}

SYNTHETIC_CAVEAT = msg(
    "These speeds are fitted on generated test hikes, not on real recorded "
    "activities, so they describe no real person."
)


# --- season and the user's notes (Phase 12) ----------------------------------------

# Fixed words for the fixed values of alpha.domain.track (Season, Condition,
# Equipment). A value not listed here is left out: report text never becomes
# explanation text. The notes are caveats only, so no model ever sees them.
SEASON_WORDS = {
    "winter": msg("winter"),
    "spring": msg("spring"),
    "summer": msg("summer"),
    "autumn": msg("autumn"),
}
CONDITION_WORDS = {
    "dry": msg("dry"),
    "wet": msg("wet"),
    "mud": msg("mud"),
    "snow": msg("snow"),
    "ice": msg("ice"),
    "hot": msg("hot"),
    "cold": msg("cold"),
    "windy": msg("windy"),
}
EQUIPMENT_WORDS = {
    "poles": msg("poles"),
    "heavy_boots": msg("heavy boots"),
    "trail_shoes": msg("trail shoes"),
    "traction": msg("microspikes or crampons"),
    "winter_gear": msg("winter gear"),
}


def _context_parts(context: dict[str, Any] | None) -> list[Text]:
    """Parts such as "summer", "conditions wet, mud": known values only."""
    if not context:
        return []
    parts = []
    season = SEASON_WORDS.get(str(context.get("season")))
    if season:
        parts.append(
            msg("{season} (meteorological season of the start date)", season=season)
        )
    conditions = [
        CONDITION_WORDS[v]
        for v in context.get("conditions") or ()
        if v in CONDITION_WORDS
    ]
    if conditions:
        parts.append(msg("conditions {items}", items=listed(", ", conditions)))
    equipment = [
        EQUIPMENT_WORDS[v]
        for v in context.get("equipment") or ()
        if v in EQUIPMENT_WORDS
    ]
    if equipment:
        parts.append(msg("equipment {items}", items=listed(", ", equipment)))
    return parts


def _context_caveat(context: dict[str, Any] | None) -> Statement | None:
    parts = _context_parts(context)
    if not parts:
        return None
    noted = len(parts) > 1 or not parts[0].endswith("start date)")
    if noted:
        return _caveat(
            msg(
                "Context: {parts}. The conditions and equipment are your own "
                "notes. ALPHA does not use them in the values above.",
                parts=listed("; ", parts),
            )
        )
    return _caveat(
        msg(
            "Context: {parts}. ALPHA does not use them in the values above.",
            parts=listed("; ", parts),
        )
    )


def _pair_context_caveat(context: dict[str, Any] | None) -> Statement | None:
    if not context:
        return None
    a = _context_parts(context.get("a"))
    b = _context_parts(context.get("b"))
    if not a and not b:
        return None
    return _caveat(
        msg(
            "Context of B: {b}. Context of A: {a}. ALPHA does not use the season "
            "or your notes in this comparison, so a difference in them is not "
            "reflected in the values above.",
            b=listed("; ", b) if b else msg("no notes"),
            a=listed("; ", a) if a else msg("no notes"),
        )
    )


# --- scenarios ---------------------------------------------------------------------


def scenarios(report: dict[str, Any]) -> Draft:
    f = FactSet()
    out: list[Statement] = []
    a, inputs, personal = report["assumptions"], report["inputs"], report["personal"]
    by_label = {s["label"]: s for s in report["scenarios"]}
    base = by_label.get("baseline") or report["scenarios"][0]

    f.add("method", "duration method", "DIN 33466", "text", "label")
    src = f.add(
        "assumptions.source", "where the speeds come from", a["source"], "text", "label"
    )
    h = f.add(
        "speed.horizontal",
        "horizontal speed",
        a["horizontal_speed_m_h"],
        "km/h",
        _prov(a),
    )
    up = f.add("speed.ascent", "ascent rate", a["ascent_rate_m_h"], "m/h", _prov(a))
    down = f.add(
        "speed.descent", "descent rate", a["descent_rate_m_h"], "m/h", _prov(a)
    )
    kind = {
        "preset": msg("the DIN 33466 standard speeds for an average hiker"),
        "user": msg("the speeds you entered"),
        "fitted": msg("speeds fitted from your own activities"),
    }[a["source"]]
    out.append(
        _say(
            msg(
                "The estimate uses the DIN 33466 method with {kind}: {h} on the "
                "flat, {up} uphill and {down} downhill.",
                kind=kind,
                h=f.show(h),
                up=f.show(up),
                down=f.show(down),
            )
            if h and up and down
            else "",
            "method",
            src,
            h,
            up,
            down,
        )
    )
    if personal:
        n = f.add(
            "personal.activities",
            "activities in the fit",
            personal["n_activities"],
            "count",
            "fitted",
        )
        r = f.add(
            "personal.routes",
            "routes in the fit",
            personal["n_routes"],
            "count",
            "fitted",
        )
        err = f.add(
            "personal.error",
            "typical prediction error (leave one route out)",
            personal["loo_median_abs_error"],
            "percent",
            "fitted",
        )
        f.add(
            "personal.effort",
            "efforts the fit uses",
            personal["effort"],
            "text",
            "label",
        )
        assert n and r and err
        out.append(
            _say(
                msg(
                    "These speeds come from {n} of your activities on {r} routes "
                    "with {effort} effort; with one route left out, the prediction "
                    "was typically off by {err}.",
                    n=f.show(n),
                    r=f.show(r),
                    effort=personal["effort"],
                    err=f.show(err),
                ),
                n,
                r,
                err,
                "personal.effort",
            )
        )
        if personal.get("synthetic_data"):
            out.append(_caveat(SYNTHETIC_CAVEAT))
        extrapolation = personal.get("extrapolation") or {}
        if extrapolation.get("steeper_than_fitted"):
            out.append(_caveat(STEEPER_CAVEAT))
        if extrapolation.get("longer_than_fitted"):
            out.append(_caveat(LONGER_CAVEAT))

    d = f.add("route.distance", "distance", inputs["distance_m"], "km", "calculated")
    asc = f.add("route.ascent", "ascent", inputs["ascent_m"], "m", "calculated")
    desc = f.add("route.descent", "descent", inputs["descent_m"], "m", "calculated")
    if d and asc and desc:
        out.append(
            _say(
                msg(
                    "The route is {d} long with {asc} of ascent and {desc} of descent.",
                    d=f.show(d),
                    asc=f.show(asc),
                    desc=f.show(desc),
                ),
                d,
                asc,
                desc,
            )
        )

    b = base["breakdown_s"]
    th = f.add(
        "estimate.baseline.horizontal",
        "time for the distance",
        b["horizontal"],
        "duration",
        "estimated",
    )
    tv = f.add(
        "estimate.baseline.vertical",
        "time for ascent and descent",
        b["vertical"],
        "duration",
        "estimated",
    )
    tm = f.add(
        "estimate.baseline.moving", "moving time", b["moving"], "duration", "estimated"
    )
    if th and tv and tm:
        larger = (
            msg("the climbing and descending part is larger")
            if b["vertical"] >= b["horizontal"]
            else msg("the distance part is larger")
        )
        out.append(
            _say(
                msg(
                    "At this pace the distance alone takes {th} and the ascent and "
                    "descent {tv}. DIN 33466 counts the larger part fully and the "
                    "smaller one by half, which gives {tm} of moving time; {larger}.",
                    th=f.show(th),
                    tv=f.show(tv),
                    tm=f.show(tm),
                    larger=larger,
                ),
                th,
                tv,
                tm,
            )
        )
    breaks = b["break"] + b["delay"]
    if breaks > 0:
        tb = f.add("estimate.breaks", "breaks and delay", breaks, "duration", "label")
        tt = f.add(
            "estimate.baseline.total",
            "total time",
            base["estimated_duration_s"],
            "duration",
            "estimated",
        )
        assert tb and tt
        out.append(
            _say(
                msg(
                    "With {tb} of breaks and delay the total is {tt}.",
                    tb=f.show(tb),
                    tt=f.show(tt),
                ),
                tb,
                tt,
            )
        )

    fast, slow = by_label.get("faster"), by_label.get("slower")
    if fast and slow:
        tf = f.add(
            "estimate.faster.total",
            "total time, faster scenario",
            fast["estimated_duration_s"],
            "duration",
            "estimated",
        )
        ts = f.add(
            "estimate.slower.total",
            "total time, slower scenario",
            slow["estimated_duration_s"],
            "duration",
            "estimated",
        )
        assert tf and ts
        meaning = (
            msg(
                "your own variation between hikes (the range a single new hike "
                "fell into in 95 % of cases)"
            )
            if personal
            else msg("the same speeds made faster or slower by a fixed factor")
        )
        out.append(
            _say(
                msg(
                    "The range runs from {tf} to {ts}; it reflects {meaning}.",
                    tf=f.show(tf),
                    ts=f.show(ts),
                    meaning=meaning,
                ),
                tf,
                ts,
            )
        )

    for i, o in enumerate(report["observed"]):
        if o["moving_time_s"] is None:
            continue
        om = f.add(
            f"observed.{i}.moving",
            "recorded moving time",
            o["moving_time_s"],
            "duration",
            "observed",
        )
        k = f.add(
            f"observed.{i}.factor",
            "speed factor that matches the recorded time",
            o["implied_speed_multiplier"],
            "factor",
            "observed",
        )
        who = (
            msg("This activity")
            if o["relation"] == "same track"
            else msg("A linked activity")
        )
        moving = f.show(om) if om else msg("an unknown")
        if k:
            k_val = float(f[k].value)
            pace = (
                msg("faster than")
                if k_val > 1.02
                else msg("slower than")
                if k_val < 0.98
                else msg("about as fast as")
            )
            text = msg(
                "{who} was recorded with {moving} moving time, which is {pace} "
                "these speeds assume: the method matches it at a speed factor of "
                "{factor} on its own distance and climb.",
                who=who,
                moving=moving,
                pace=pace,
                factor=f.show(k),
            )
        else:
            text = msg(
                "{who} was recorded with {moving} moving time.", who=who, moving=moving
            )
        out.append(_say(text, om, k))
    if any("part of the fit" in n for n in report["uncertainty_notes"]):
        out.append(
            _caveat(
                msg(
                    "This activity is itself one of the activities the speeds were "
                    "fitted on, so the comparison is not an independent check.",
                )
            )
        )
    return f, tuple(s for s in out if s.text)


def _prov(a: dict[str, Any]) -> Any:
    return {"preset": "reference", "user": "label", "fitted": "fitted"}[a["source"]]


# --- elevation check ---------------------------------------------------------------


def elevation(report: dict[str, Any]) -> Draft:
    f = FactSet()
    out: list[Statement] = []
    series, c = report["elevation_series"], report["comparison"]
    name = f.add("dem.name", "elevation model", series["dataset_name"], "text", "label")
    f.add("dem.kind", "model type", series["surface"], "text", "label")
    ar = f.add(
        "ascent.recorded",
        "ascent from your recording",
        c["ascent_recorded_m"],
        "m",
        "calculated",
    )
    ad = f.add(
        "ascent.model",
        "ascent from the elevation model",
        c["ascent_dem_m"],
        "m",
        "calculated",
    )
    if ar and ad:
        diff = float(f[ad].value) - float(f[ar].value)
        dd = f.add(
            "ascent.difference",
            "model minus recorded ascent",
            abs(diff),
            "m",
            "calculated",
        )
        assert dd
        side = msg("more") if diff > 0 else msg("less")
        text = msg(
            "Your recording gives {ar} of ascent, the {dataset_name} model {ad}: "
            "{dd} {side}.",
            ar=f.show(ar),
            dataset_name=series["dataset_name"],
            ad=f.show(ad),
            dd=f.show(dd),
            side=side,
        )
        out.append(_say(text, ar, ad, dd, name, "dem.kind"))
        if series["surface"] == "surface" and diff > 0:
            out.append(
                _caveat(
                    msg(
                        "This is a surface model, which follows treetops and roofs, so "
                        "in forest it tends to add ascent that is not on the ground.",
                    )
                )
            )
    elif ar:
        out.append(
            _say(
                msg(
                    "The model does not cover the whole track, so it gives no ascent "
                    "to compare with your {ar}.",
                    ar=f.show(ar),
                ),
                ar,
            )
        )
    med = f.add(
        "difference.median",
        "typical offset (recorded minus model)",
        c["median_difference_m"],
        "m",
        "calculated",
    )
    sd = f.add(
        "difference.spread",
        "spread of the difference",
        c["std_difference_m"],
        "m",
        "calculated",
    )
    if med and sd:
        out.append(
            _say(
                msg(
                    "Along the track your recorded height differs from the model by "
                    "{med} on median, with a spread of {sd}.",
                    med=f.show(med),
                    sd=f.show(sd),
                ),
                med,
                sd,
            )
        )
    drift = c.get("drift")
    if drift:
        rng = f.add("drift.range", "drift range", drift["range_m"], "m", "calculated")
        st = f.add(
            "drift.start",
            "difference at the start",
            drift["start_m"],
            "m",
            "calculated",
        )
        en = f.add(
            "drift.end", "difference at the end", drift["end_m"], "m", "calculated"
        )
        assert rng and st and en
        warned = any(w["code"] == "ELEVATION_DRIFT" for w in report["warnings"])
        if warned:
            out.append(
                _say(
                    msg(
                        "The difference changes along the way: smoothed over a few "
                        "hundred metres it moves from {st} at the start to {en} at the "
                        "end, a range of {rng}.",
                        st=f.show(st),
                        en=f.show(en),
                        rng=f.show(rng),
                    ),
                    st,
                    en,
                    rng,
                )
            )
            out.append(
                _caveat(
                    msg(
                        "That pattern looks like drift of the recorded (barometric) "
                        "height, so ascent from the recording is affected.",
                    )
                )
            )
        else:
            out.append(
                _say(
                    msg(
                        "The smoothed difference stays within a range of {rng}, "
                        "so there is no sign of drift.",
                        rng=f.show(rng),
                    ),
                    rng,
                )
            )
    slope = report.get("terrain_slope")
    if slope and slope["median_deg"] is not None:
        sm = f.add(
            "slope.median",
            "median terrain slope",
            slope["median_deg"],
            "deg",
            "calculated",
        )
        s90 = f.add(
            "slope.p90",
            "terrain slope that 90 % of the distance stays below",
            slope["p90_deg"],
            "deg",
            "calculated",
        )
        sx = f.add(
            "slope.max", "steepest terrain slope", slope["max_deg"], "deg", "calculated"
        )
        assert sm and s90 and sx
        out.append(
            _say(
                msg(
                    "The ground around the track has a median slope of {sm}; 90 % of "
                    "the distance is below {s90}, and the steepest point reaches "
                    "{sx}.",
                    sm=f.show(sm),
                    s90=f.show(s90),
                    sx=f.show(sx),
                ),
                sm,
                s90,
                sx,
            )
        )
        out.append(
            _caveat(
                msg(
                    "Terrain slope describes the ground beside the path, not the "
                    "steepness of the path itself, and it is not a hazard rating.",
                )
            )
        )
    return f, tuple(out)


# --- baseline ---------------------------------------------------------------------


def baseline(report: dict[str, Any]) -> Draft:
    f = FactSet()
    out: list[Statement] = []
    one, two = report["models"]["multiplier"], report["models"]["split"]
    eff = report["effort"]
    # Counts of recorded activities are observed. Generated hikes were never
    # recorded, so a synthetic fit keeps them as labels: "recorded" is then
    # rejected by the provenance guard (ADR-021).
    counted: Provenance = "label" if report.get("synthetic_data") else "observed"
    na = f.add(
        "activities", "activities used", report["n_activities"], "count", counted
    )
    nr = f.add("routes", "distinct routes", report["n_routes"], "count", counted)
    f.add("effort.fitted_on", "efforts fitted", eff["fitted_on"], "text", "label")
    assert na is not None and nr is not None
    # Activities without an effort count as normal (EFFORT_SELECTIONS).
    efforts = {
        "normal": msg("normal effort or no effort set"),
        "all": msg("any effort"),
    }.get(eff["fitted_on"]) or msg("{effort} effort", effort=eff["fitted_on"])
    out.append(
        _say(
            msg(
                "Your personal speeds are fitted on {na} activities from {nr} "
                "different routes with {efforts}.",
                na=f.show(na),
                nr=f.show(nr),
                efforts=efforts,
            ),
            na,
            nr,
            "effort.fitted_on",
        )
    )
    if report.get("synthetic_data"):
        out.append(_caveat(SYNTHETIC_CAVEAT))
    for trend in (report.get("diagnostics") or {}).get("trends", []):
        if trend["flagged"]:
            out.append(_caveat(TREND_CAVEATS[trend["against"]]))
    need1 = f.add(
        "model1.min_routes", "routes model 1 needs", one["min_routes"], "count", "label"
    )
    if one["speed_multiplier"] is None:
        out.append(
            _say(
                msg(
                    "That is not enough yet for even the simplest model, which needs "
                    "{need1} routes.",
                    need1=f.show(need1 or ""),
                ),
                need1,
            )
        )
    else:
        k = f.add(
            "model1.factor",
            "your speed factor against the DIN standard",
            one["speed_multiplier"],
            "factor",
            "fitted",
        )
        lo, hi = one["single_activity_interval_95"]
        klo = f.add(
            "model1.single.low", "lower end for one new hike", lo, "factor", "fitted"
        )
        khi = f.add(
            "model1.single.high", "upper end for one new hike", hi, "factor", "fitted"
        )
        e1 = f.add(
            "model1.error",
            "typical error with one route left out",
            one["validation"]["median_abs_error"],
            "percent",
            "fitted",
        )
        assert k and klo and khi and e1
        out.append(
            _say(
                msg(
                    "Model 1 gives you a speed factor of {k} against the DIN "
                    "standard hiker (\u00d71.00 is the DIN average). A single new hike "
                    "may land anywhere between {klo} and {khi}; with one route left "
                    "out, the predicted moving time was typically off by {e1}.",
                    k=f.show(k),
                    klo=f.show(klo),
                    khi=f.show(khi),
                    e1=f.show(e1),
                ),
                k,
                klo,
                khi,
                e1,
            )
        )
    need2 = f.add(
        "model2.min_routes", "routes model 2 needs", two["min_routes"], "count", "label"
    )
    if two["horizontal_factor"] is None:
        out.append(
            _say(
                msg(
                    "Model 2, which separates flat speed from ascent and descent "
                    "speed, is not fitted yet: {reason}.",
                    reason=two["reason"],
                ),
                need2,
            )
        )
    else:
        kh = f.add(
            "model2.flat",
            "flat speed factor",
            two["horizontal_factor"],
            "factor",
            "fitted",
        )
        kv = f.add(
            "model2.vertical",
            "ascent and descent speed factor",
            two["vertical_factor"],
            "factor",
            "fitted",
        )
        e2 = f.add(
            "model2.error",
            "typical error with one route left out",
            two["validation"]["median_abs_error"],
            "percent",
            "fitted",
        )
        assert kh and kv and e2
        out.append(
            _say(
                msg(
                    "Model 2 separates the two: {kh} on the flat and {kv} for ascent "
                    "and descent, with a typical error of {e2}.",
                    kh=f.show(kh),
                    kv=f.show(kv),
                    e2=f.show(e2),
                ),
                kh,
                kv,
                e2,
            )
        )
    for i, g in enumerate(eff["observed_by_effort"]):
        gk = f.add(
            f"effort.{i}.factor",
            f"observed speed factor, {g['effort']} effort",
            g["mean_implied_multiplier"],
            "factor",
            "observed",
        )
        gn = f.add(
            f"effort.{i}.count",
            f"activities with {g['effort']} effort",
            g["n_activities"],
            "count",
            "observed",
        )
        assert gk and gn
        who = (
            msg("Activities without an effort note")
            if g["effort"] == "not stated"
            else msg("Activities you marked as {effort}", effort=g["effort"])
        )
        out.append(
            _say(
                msg(
                    "{who} ({gn}) averaged a speed factor of {gk}.",
                    who=who,
                    gn=f.show(gn),
                    gk=f.show(gk),
                ),
                gk,
                gn,
            )
        )
    if eff["observed_by_effort"] and len(eff["observed_by_effort"]) > 1:
        out.append(
            _caveat(
                msg(
                    "These averages compare efforts on different routes, so terrain "
                    "may explain part of the difference.",
                )
            )
        )
    return f, tuple(out)


# --- comparison --------------------------------------------------------------------

# Gradient bands (DATA_MODEL.md §5.6) in words. Numbers here are the band
# limits, part of the template's own wording.
_BANDS = {
    "< -25": msg("downhill steeper than 25 %"),
    "-25..-15": msg("downhill between 15 and 25 %"),
    "-15..-5": msg("downhill between 5 and 15 %"),
    "-5..5": msg("nearly level ground (under 5 %)"),
    "5..15": msg("uphill between 5 and 15 %"),
    "15..25": msg("uphill between 15 and 25 %"),
    "25..40": msg("uphill between 25 and 40 %"),
    ">= 40": msg("uphill steeper than 40 %"),
}

# metric -> (key, words, unit, (word if B is more, if B is less))
_METRICS: tuple[tuple[str, str, str, Unit, tuple[str, str]], ...] = (
    ("distance_m", "distance", msg("distance"), "km", (msg("longer"), msg("shorter"))),
    ("ascent_m", "ascent", msg("ascent"), "m", (msg("more"), msg("less"))),
    ("descent_m", "descent", msg("descent"), "m", (msg("more"), msg("less"))),
    (
        "max_elevation_m",
        "highest",
        msg("highest point"),
        "m",
        (msg("higher"), msg("lower")),
    ),
)


def comparison(report: dict[str, Any]) -> Draft:
    """Track B against track A (``alpha compare A B``). Values stand next to
    their letter ("B 554 m, A 1192 m"), so ``guards.pair_problems`` can tell
    a swap; the direction of each difference is a fact of its own."""
    f = FactSet()
    out: list[Statement] = []
    ta = f.add("a.track", "track A", f"#{report['a']['id']}", "text", "label")
    tb = f.add("b.track", "track B", f"#{report['b']['id']}", "text", "label")
    out.append(
        _say(
            msg(
                "This compares track B ({tb}) against track A ({ta}).",
                tb=f.show(tb or ""),
                ta=f.show(ta or ""),
            ),
            ta,
            tb,
        )
    )
    metrics = {m["metric"]: m for m in report["metrics"]}
    for metric, key, words, unit, (up, down) in _METRICS:
        m = metrics.get(metric)
        if m is None or m["a"] is None or m["b"] is None:
            continue
        a = f.add(f"a.{key}", f"{words} of track A", m["a"], unit, "calculated")
        b = f.add(f"b.{key}", f"{words} of track B", m["b"], unit, "calculated")
        assert a and b
        delta = float(m["b"]) - float(m["a"])
        if f[a].display() == f[b].display():
            out.append(
                _say(
                    msg(
                        "Both have the same {words}: B {b}, A {a}.",
                        words=words,
                        b=f.show(b),
                        a=f.show(a),
                    ),
                    a,
                    b,
                )
            )
            continue
        word = up if delta > 0 else down
        d = f.add(
            f"diff.{key}", f"difference in {words}", abs(delta), unit, "calculated"
        )
        w = f.add(f"dir.{key}", f"B against A in {words}", word, "text", "label")
        assert d and w
        sd, sb, sa = f.show(d), f.show(b), f.show(a)
        if key == "distance":
            text = msg(
                "B is {d} {word} than A: B {b}, A {a}.", d=sd, word=word, b=sb, a=sa
            )
        elif key == "highest":
            text = msg(
                "The highest point of B is {d} {word} than that of A: B {b}, A {a}.",
                d=sd,
                word=word,
                b=sb,
                a=sa,
            )
        elif key == "ascent":
            text = msg(
                "B has {d} {word} ascent than A: B {b} of ascent, A {a}.",
                d=sd,
                word=word,
                b=sb,
                a=sa,
            )
        else:
            text = msg(
                "B has {d} {word} descent than A: B {b} of descent, A {a}.",
                d=sd,
                word=word,
                b=sb,
                a=sa,
            )
        out.append(_say(text, d, w, b, a))

    moving = metrics.get("moving_time_s")
    if moving and moving["a"] is not None and moving["b"] is not None:
        a = f.add(
            "a.moving", "moving time of track A", moving["a"], "duration", "observed"
        )
        b = f.add(
            "b.moving", "moving time of track B", moving["b"], "duration", "observed"
        )
        assert a and b
        out.append(
            _say(
                msg(
                    "Recorded moving time: B {b}, A {a}.",
                    b=f.show(b),
                    a=f.show(a),
                ),
                b,
                a,
            )
        )

    bands = [
        g for g in report["gradient_bands_m"] if g["material"] and g["band"] in _BANDS
    ]
    if bands:
        g = max(bands, key=lambda x: abs(x["delta"]))
        label = f.add("band.label", "gradient band", _BANDS[g["band"]], "text", "label")
        a = f.add(
            "a.band", "distance of track A in that band", g["a"], "km", "calculated"
        )
        b = f.add(
            "b.band", "distance of track B in that band", g["b"], "km", "calculated"
        )
        d = f.add(
            "diff.band", "difference in that band", abs(g["delta"]), "km", "calculated"
        )
        word = msg("more") if g["delta"] > 0 else msg("less")
        w = f.add("dir.band", "B against A in that band", word, "text", "label")
        assert label and a and b and d and w
        out.append(
            _say(
                msg(
                    "The largest difference by gradient is on {band}: B has {d} "
                    "{word} of it than A, B {b}, A {a}.",
                    band=_BANDS[g["band"]],
                    d=f.show(d),
                    word=word,
                    b=f.show(b),
                    a=f.show(a),
                ),
                label,
                d,
                w,
                b,
                a,
            )
        )

    steep = report.get("steepest_climb") or {}
    if steep.get("a") and steep.get("b"):
        a = f.add(
            "a.steepest",
            "mean gradient of the steepest climb of track A",
            steep["a"]["mean_gradient_percent"] / 100,
            "percent",
            "calculated",
        )
        b = f.add(
            "b.steepest",
            "mean gradient of the steepest climb of track B",
            steep["b"]["mean_gradient_percent"] / 100,
            "percent",
            "calculated",
        )
        assert a and b
        out.append(
            _say(
                msg(
                    "The steepest climb section averages B {b}, A {a}.",
                    b=f.show(b),
                    a=f.show(a),
                ),
                b,
                a,
            )
        )
    if report.get("paths"):
        out += _path_comparison(f, report["paths"])
    # ALPHA's own notes: unknown values, different sources, and that the
    # differences describe the tracks only. Shown verbatim, never reworded.
    out += [_caveat(note) for note in report["notes"]]
    if (noted := _pair_context_caveat(report.get("context"))) is not None:
        out.append(noted)
    return f, tuple(out)


def _path_comparison(f: FactSet, paths: dict[str, Any]) -> list[Statement]:
    """Path type and surface of B against A (ADR-025), as shares of each
    track's whole length. Each share stands after its letter and its word
    ("tracks B 46 %, A 31 %"): guards.pair_problems and term_problems."""
    out: list[Statement] = []
    cov = paths["coverage"]
    on = {
        side: f.add(
            f"{side}.paths.on_ways",
            f"share of track {side.upper()} on mapped ways",
            cov[side]["matched_m"] / cov[side]["total_m"],
            "percent",
            "calculated",
        )
        for side in ("a", "b")
        if cov[side]["total_m"] > 0
    }
    if on.get("a") and on.get("b"):
        out.append(
            _say(
                msg(
                    "On ways mapped in OpenStreetMap: B {b}, A {a} of the whole "
                    "length.",
                    b=f.show(on["b"] or ""),
                    a=f.show(on["a"] or ""),
                ),
                on["b"],
                on["a"],
            )
        )
    for rows, words, fallback, title, prefix in (
        (paths["by_category"], PATH_WORDS, "other", msg("By type of way"), "type"),
        (
            paths["by_surface_group"],
            SURFACE_WORDS,
            "unknown",
            msg("By surface"),
            "surface",
        ),
    ):
        parts: list[Text] = []
        keys: list[str] = []
        for r in rows:
            word, term = words.get(r["key"], words[fallback])
            a = f.add(
                f"a.{prefix}.{r['key']}",
                f"share of track A: {word}",
                r["a_share"],
                "percent",
                "calculated",
                term=term,
            )
            b = f.add(
                f"b.{prefix}.{r['key']}",
                f"share of track B: {word}",
                r["b_share"],
                "percent",
                "calculated",
                term=term,
            )
            if a and b:
                parts.append(
                    msg("{word} B {b}, A {a}", word=word, b=f.show(b), a=f.show(a))
                )
                keys += [b, a]
        if parts:
            out.append(
                _say(
                    msg(
                        "{title} (share of the whole length): {parts}.",
                        title=title,
                        parts=listed("; ", parts),
                    ),
                    *keys,
                )
            )
    out.append(_caveat(PATHS_CAVEAT))
    return out


# --- path type and surface (ADR-025) -----------------------------------------------

# Category / surface group -> (words in the template, regex of words that name
# it in English and German, for guards.term_problems).
PATH_WORDS: dict[str, tuple[str, str]] = {
    "path": (
        msg("footpaths"),
        r"foot ?paths?|paths?|trails?|Fu(?:ß|ss)wege?n?|Pfade?n?|Wanderwege?n?",
    ),
    # OSM's highway=track. Not the bare word "track": that names the GPX
    # tracks themselves ("track B 12 %"), so it would mislead term_problems.
    "track": (
        msg("forest roads"),
        r"forest roads?|forest tracks?|farm tracks?|Forstwege?n?|Fahrwege?n?|"
        r"Wirtschaftswege?n?|Feldwege?n?|Waldwege?n?|Schotterwege?n?",
    ),
    "road": (msg("roads"), r"roads?|streets?|Stra(?:ß|ss)en?"),
    "steps": (msg("steps"), r"steps|stairs|Stufen|Treppen?"),
    "cycleway": (msg("cycle ways"), r"cycle ?ways?|Radwege?n?"),
    "other": (msg("other ways"), r"other ways?|andere Wege?n?|sonstige Wege?n?"),
}
SURFACE_WORDS: dict[str, tuple[str, str]] = {
    "paved": (msg("paved"), r"paved|befestigt\w*|asphalt\w*"),
    "unpaved": (msg("unpaved"), r"unpaved|unbefestigt\w*"),
    "unknown": (
        msg("no surface mapped"),
        r"no surface(?: mapped)?|unknown|unbekannt\w*|"
        r"(?:ohne|keine) (?:Angabe\w*(?: zur Oberfl(?:ä|ae)che)?|Oberfl(?:ä|ae)che\w*|"
        r"Belag\w*)",
    ),
}
PATHS_CAVEAT = msg(
    "This is what OpenStreetMap contributors have mapped, which can be "
    "incomplete or out of date. Path type and surface describe the way; they "
    "are not a rating of how hard or how safe it is."
)


def paths(report: dict[str, Any]) -> Draft:
    f = FactSet()
    out: list[Statement] = []
    t = report["total"]
    tot = f.add("paths.total", "length of the track", t["total_m"], "km", "calculated")
    on = f.add(
        "paths.matched", "distance on mapped ways", t["matched_m"], "km", "calculated"
    )
    assert tot and on
    out.append(
        _say(
            msg(
                "Of the track's {tot}, {on} follow ways mapped in OpenStreetMap.",
                tot=f.show(tot),
                on=f.show(on),
            ),
            tot,
            on,
        )
    )
    if t["unmatched_m"] > 0:
        off = f.add(
            "paths.unmatched",
            "distance with no mapped way near",
            t["unmatched_m"],
            "km",
            "calculated",
        )
        limit = f.add(
            "paths.limit",
            "matching distance",
            report["params"]["max_distance_m"],
            "m",
            "label",
        )
        assert off and limit
        out.append(
            _say(
                msg(
                    "For {off}, no mapped way lies within {limit} of the track: "
                    "off-trail, or a way missing from the map.",
                    off=f.show(off),
                    limit=f.show(limit),
                ),
                off,
                limit,
            )
        )
    if t["not_covered_m"] > 0:
        outside = f.add(
            "paths.not_covered",
            "distance outside the map data read",
            t["not_covered_m"],
            "km",
            "calculated",
        )
        assert outside
        out.append(
            _say(
                msg(
                    "{outside} lie outside the map data that was read.",
                    outside=f.show(outside),
                ),
                outside,
            )
        )

    types = []
    for category, metres in t["by_category_m"].items():
        word, term = PATH_WORDS.get(category, PATH_WORDS["other"])
        k = f.add(
            f"type.{category}",
            f"distance on {word}",
            metres,
            "km",
            "calculated",
            term=term,
        )
        if k:
            types.append((word, k))
    if types:
        out.append(
            _say(
                msg(
                    "By type of way: {items}.",
                    items=listed(
                        ", ",
                        (
                            msg("{word} {value}", word=w, value=f.show(k))
                            for w, k in types
                        ),
                    ),
                ),
                *(k for _, k in types),
            )
        )
    surfaces = []
    for group, metres in t["by_surface_group_m"].items():
        word, term = SURFACE_WORDS.get(group, SURFACE_WORDS["unknown"])
        k = f.add(
            f"surface.{group}",
            f"distance {word}",
            metres,
            "km",
            "calculated",
            term=term,
        )
        if k:
            surfaces.append((word, k))
    if surfaces:
        out.append(
            _say(
                msg(
                    "By surface: {items}.",
                    items=listed(
                        ", ",
                        (
                            msg("{word} {value}", word=w, value=f.show(k))
                            for w, k in surfaces
                        ),
                    ),
                ),
                *(k for _, k in surfaces),
            )
        )

    climbs = [
        c
        for c in report["climb_sections"]
        if c["direction"] == "up" and c["paths"]["by_category_m"]
    ]
    if climbs:
        c = max(climbs, key=lambda x: x["end_distance_m"] - x["start_distance_m"])
        category, metres = next(iter(c["paths"]["by_category_m"].items()))
        word, _ = PATH_WORDS.get(category, PATH_WORDS["other"])
        start = f.add(
            "climb.from",
            "where the longest climb starts",
            c["start_distance_m"],
            "km",
            "calculated",
        )
        end = f.add(
            "climb.to",
            "where the longest climb ends",
            c["end_distance_m"],
            "km",
            "calculated",
        )
        main = f.add(
            "climb.main",
            f"distance on {word} in the longest climb",
            metres,
            "km",
            "calculated",
        )
        assert start and end and main
        out.append(
            _say(
                msg(
                    "The longest climb, from {start} to {end} along the track, is "
                    "mostly on {word} ({main}).",
                    start=f.show(start),
                    end=f.show(end),
                    word=word,
                    main=f.show(main),
                ),
                start,
                end,
                main,
            )
        )
    out.append(_caveat(PATHS_CAVEAT))
    return f, tuple(out)


# --- one track's analysis (alpha show ID) ---------------------------------------

_KIND_NOUN = {"planned": msg("planned route"), "activity": msg("activity")}
STEEP_PERCENT = 25  # template wording: "steeper than 25 %", a band limit (§5.6)


def track(report: dict[str, Any]) -> Draft:
    """One stored track: size, times, gradient, and the largest climb. The
    GPX name is not used: it is untrusted text and never enters a prompt.
    Values that could be swapped stand next to their own words
    (guards.anchor_problems: ascent/descent, moving/stopped, ...)."""
    f = FactSet()
    out: list[Statement] = []
    s = {k: v["value"] for k, v in report["summary"].items()}
    kind = report["track"]["kind"]["value"]
    noun = _KIND_NOUN.get(kind) or msg("GPX track")
    ref = f.add("track.id", "the track", f"#{report['stored']['id']}", "text", "label")
    dist = f.add("route.distance", "distance", s["distance_m"], "km", "calculated")
    assert ref and dist
    out.append(
        _say(
            msg(
                "This {noun} ({ref}) is {dist} long.",
                noun=noun,
                ref=f.show(ref),
                dist=f.show(dist),
            ),
            ref,
            dist,
        )
    )

    up = f.add("route.ascent", "ascent", s["ascent_m"], "m", "calculated")
    down = f.add("route.descent", "descent", s["descent_m"], "m", "calculated")
    low = f.add("track.lowest", "lowest point", s["min_elevation_m"], "m", "calculated")
    high = f.add(
        "track.highest", "highest point", s["max_elevation_m"], "m", "calculated"
    )
    if up and down:
        out.append(
            _say(
                msg(
                    "It has {up} of ascent and {down} of descent.",
                    up=f.show(up),
                    down=f.show(down),
                ),
                up,
                down,
            )
        )
    else:
        out.append(
            _say(
                msg(
                    "It has no usable elevation, so ascent and descent are unknown.",
                )
            )
        )
    if low and high:
        out.append(
            _say(
                msg(
                    "The lowest point is at {low}, the highest at {high}.",
                    low=f.show(low),
                    high=f.show(high),
                ),
                low,
                high,
            )
        )

    if kind == "planned":
        out.append(_say(msg("A planned route has no recorded times.")))
    elif s["elapsed_time_s"] is not None and s["moving_time_s"] is not None:
        total = f.add(
            "track.elapsed", "elapsed time", s["elapsed_time_s"], "duration", "observed"
        )
        moving = f.add(
            "track.moving", "moving time", s["moving_time_s"], "duration", "observed"
        )
        stopped = f.add(
            "track.stopped", "stopped time", s["stopped_time_s"], "duration", "observed"
        )
        stops = f.add(
            "track.stops", "number of stops", s["stop_count"], "count", "observed"
        )
        assert total and moving
        keys = [total, moving]
        if stopped and stops and s["stop_count"] == 1:
            keys += [stopped, stops]
            text = msg(
                "Recorded: {total} in total, of which {moving} moving and "
                "{stopped} stopped (1 stop).",
                total=f.show(total),
                moving=f.show(moving),
                stopped=f.show(stopped),
            )
        elif stopped and stops:
            keys += [stopped, stops]
            text = msg(
                "Recorded: {total} in total, of which {moving} moving and "
                "{stopped} stopped ({stops} stops).",
                total=f.show(total),
                moving=f.show(moving),
                stopped=f.show(stopped),
                stops=f.show(stops),
            )
        elif stopped:
            keys.append(stopped)
            text = msg(
                "Recorded: {total} in total, of which {moving} moving and "
                "{stopped} stopped.",
                total=f.show(total),
                moving=f.show(moving),
                stopped=f.show(stopped),
            )
        else:
            text = msg(
                "Recorded: {total} in total, of which {moving} moving.",
                total=f.show(total),
                moving=f.show(moving),
            )
        out.append(_say(text, *keys))

    bands = report["gradient_distribution_m"]
    known = {b: m for b, m in bands.items() if b in _BANDS and m}
    if known:
        band = max(known, key=lambda b: known[b])
        label = f.add("gradient.label", "gradient band", _BANDS[band], "text", "label")
        most = f.add(
            "gradient.most", "distance in that band", known[band], "km", "calculated"
        )
        assert label and most
        out.append(
            _say(
                msg(
                    "By gradient, the largest part of the distance is {band}: {most}.",
                    band=_BANDS[band],
                    most=f.show(most),
                ),
                label,
                most,
            )
        )
        steep_up = sum(bands.get(b, 0.0) for b in ("25..40", ">= 40"))
        steep_down = bands.get("< -25", 0.0)
        if steep_up or steep_down:
            k_up = f.add(
                "gradient.steep_up",
                f"distance uphill steeper than {STEEP_PERCENT} %",
                steep_up,
                "km",
                "calculated",
            )
            k_down = f.add(
                "gradient.steep_down",
                f"distance downhill steeper than {STEEP_PERCENT} %",
                steep_down,
                "km",
                "calculated",
            )
            assert k_up and k_down
            out.append(
                _say(
                    msg(
                        "Steeper than {STEEP_PERCENT} %: {k_up} uphill, {k_down} "
                        "downhill.",
                        STEEP_PERCENT=STEEP_PERCENT,
                        k_up=f.show(k_up),
                        k_down=f.show(k_down),
                    ),
                    k_up,
                    k_down,
                )
            )

    climbs = [c for c in report["climb_sections"] if c["direction"] == "up"]
    if climbs:
        count = f.add(
            "climb.count",
            "number of climb sections",
            len(climbs),
            "count",
            "calculated",
        )
        c = max(climbs, key=lambda x: x["elevation_change_m"])
        start = f.add(
            "climb.from",
            "where the largest climb starts",
            c["start_distance_m"],
            "km",
            "calculated",
        )
        end = f.add(
            "climb.to",
            "where the largest climb ends",
            c["end_distance_m"],
            "km",
            "calculated",
        )
        gain = f.add(
            "climb.gain",
            "ascent of the largest climb",
            c["elevation_change_m"],
            "m",
            "calculated",
        )
        mean = f.add(
            "climb.mean",
            "mean gradient of the largest climb",
            c["mean_gradient_percent"] / 100,
            "percent",
            "calculated",
        )
        steepest = f.add(
            "climb.max",
            "steepest 50 m bin of the largest climb",
            c["max_bin_gradient_percent"] / 100,
            "percent",
            "calculated",
        )
        assert count and start and end and gain and mean and steepest
        out.append(
            _say(
                msg("ALPHA finds 1 uphill climb section.")
                if len(climbs) == 1
                else msg(
                    "ALPHA finds {count} uphill climb sections.", count=f.show(count)
                ),
                count,
            )
        )
        out.append(
            _say(
                msg(
                    "The largest climb runs from {start} to {end} along the track "
                    "and gains {gain}, on average {mean}, at most {steepest} over 50 "
                    "m.",
                    start=f.show(start),
                    end=f.show(end),
                    gain=f.show(gain),
                    mean=f.show(mean),
                    steepest=f.show(steepest),
                ),
                start,
                end,
                gain,
                mean,
                steepest,
            )
        )

    series = report.get("elevation_series") or {}
    if series.get("source") == "dem":
        out.append(
            _caveat(
                msg(
                    "Elevation from the DEM {dataset_name}. {attribution}",
                    dataset_name=series["dataset_name"],
                    attribution=series["attribution"],
                )
            )
        )
    else:
        out.append(
            _caveat(
                msg(
                    "Elevation as recorded in the GPX file: ascent and descent "
                    "depend on the device and on ALPHA's ascent threshold.",
                )
            )
        )
    # ALPHA's own warnings about this track, shown verbatim.
    out += [_caveat(w["message"]) for w in report.get("warnings", [])]
    if (
        kind == "activity"
        and (noted := _context_caveat(report.get("context"))) is not None
    ):
        out.append(noted)
    return f, tuple(out)


TOPICS: dict[str, Callable[[dict[str, Any]], Draft]] = {
    "scenarios": scenarios,
    "elevation": elevation,
    "baseline": baseline,
    "comparison": comparison,
    "paths": paths,
    "track": track,
}
