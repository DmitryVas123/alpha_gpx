"""Plain text for a stretch, pacing, walks of the same line, the duration
methods along one hike, and the recorded clock for a replay."""

from typing import TextIO

from alpha.application.methods_along import MethodsAlongView
from alpha.application.pacing import PacingView
from alpha.application.replay import ReplayView
from alpha.application.same_line import SameLineView
from alpha.application.stretch import StretchView
from alpha.cli.render.common import hm, up_down
from alpha.cli.render.tracks import record_line
from alpha.domain.methods_along import SPREAD_CLASSES
from alpha.domain.pacing import PACE_ALONG_CHANCE, PACE_WINDOW_M, PaceAlong
from alpha.domain.replay import STOP_MIN_S
from alpha.domain.scenarios import SCENARIO_METHODS


def stretch(v: StretchView, out: TextIO) -> None:
    """A stretch of the profile (ADR-048)."""
    s = v.stretch
    print(record_line(v.record), file=out)
    series = "recorded" if v.dem is None else f"DEM {v.dem.dataset_id}"
    print(
        f"  Stretch {s.start_distance_m / 1000:.2f}-{s.end_distance_m / 1000:.2f} km"
        f" (calculated; elevation: {series}; widened to whole 50 m bins)",
        file=out,
    )
    print(f"  Distance        {s.distance_m / 1000:.2f} km", file=out)
    if s.ascent_m is not None and s.descent_m is not None:
        print(f"  Ascent/descent  {up_down(s.ascent_m, s.descent_m)}", file=out)
        print(
            f"  Elevation       {s.ele_start_m:.0f} m -> {s.ele_end_m:.0f} m"
            f" (lowest {s.min_elevation_m:.0f} m, highest {s.max_elevation_m:.0f} m)",
            file=out,
        )
    else:
        print("  Elevation       unknown", file=out)
    if s.average_gradient_percent is not None:
        steep = []
        if s.steepest_up_percent is not None:
            steep.append(f"steepest up {s.steepest_up_percent:.0f} %")
        if s.steepest_down_percent is not None:
            steep.append(f"steepest down {s.steepest_down_percent:.0f} %")
        extra = f" ({', '.join(steep)})" if steep else ""
        print(
            f"  Gradient        average {s.average_gradient_percent:.1f} %{extra}",
            file=out,
        )
    if s.moving_s is None:
        print("  Time            unknown (no recorded time)", file=out)
    else:
        speed = "-" if s.speed_m_s is None else f"{s.speed_m_s * 3.6:.1f} km/h"
        print(
            f"  Time            moving {hm(s.moving_s)}, not moving "
            f"{hm(s.not_moving_s)}; {speed}",
            file=out,
        )
        if s.ascent_m_h is not None and s.descent_m_h is not None:
            print(
                f"  Per moving hour {up_down(s.ascent_m_h, s.descent_m_h)}",
                file=out,
            )
    for w in s.warnings:
        print(f"  Warning: {w.code} ({w.count} in this stretch)", file=out)


def pacing(v: PacingView, out: TextIO) -> None:
    """Pace by gradient band and along the way (ADR-033)."""
    print(record_line(v.record), file=out)
    p = v.pacing
    if p is None:
        print(f"  Pacing unknown: {v.unknown_reason}.", file=out)
        return
    series = "recorded" if v.dem is None else f"DEM {v.dem.dataset_id}"
    print(
        f"  Pacing (calculated; elevation: {series}); moving {hm(p.moving_s)}",
        file=out,
    )
    print(
        "  By gradient (%):   distance    moving  not moving     speed  vertical",
        file=out,
    )
    for b in p.bands:
        if b.distance_m < 5:  # shown as 0.00 km: its speed would be noise
            continue
        speed = "-" if b.speed_m_s is None else f"{b.speed_m_s * 3.6:.1f} km/h"
        vertical = "-" if b.vertical_m_h is None else f"{b.vertical_m_h:.0f} m/h"
        print(
            f"    {b.band:<12} {b.distance_m / 1000:8.2f} km  {hm(b.moving_s):>8}"
            f"  {hm(b.not_moving_s):>10}  {speed:>8}  {vertical:>8}",
            file=out,
        )
    print(f"  Along the way ({len(p.parts)} parts of distance):", file=out)
    for x in p.parts:
        updown = (
            "-"
            if x.ascent_m is None or x.descent_m is None
            else up_down(x.ascent_m, x.descent_m)
        )
        factor = "-" if x.speed_factor is None else f"x{x.speed_factor:.2f}"
        print(
            f"    {x.index + 1}  {x.start_distance_m / 1000:5.1f}-"
            f"{x.end_distance_m / 1000:.1f} km  {updown:>17}  moving "
            f"{hm(x.moving_s)}, not moving {hm(x.not_moving_s)}, DIN standard "
            f"{hm(x.din_moving_s)}  {factor}",
            file=out,
        )
    ratio = p.last_to_first
    if ratio is not None:
        print(
            f"  Last part against the first, for its terrain: x{ratio:.2f} "
            "(descriptive: it does not say why).",
            file=out,
        )
        beyond = p.last_to_first_beyond_chance
        if beyond is not None:
            print(
                "  "
                + (
                    "Outside the range chance alone gives (0.82-1.07)."
                    if beyond
                    else "Within the range chance alone gives (0.82-1.07): "
                    "no difference ALPHA can tell apart from chance."
                ),
                file=out,
            )
    _pace_along(p.along, out)
    print(
        "  Speed factor: DIN 33466 standard moving time / recorded moving time; "
        "above 1 is faster than the standard hiker.",
        file=out,
    )


def _pace_along(a: PaceAlong | None, out: TextIO) -> None:
    """The text twin of the profile coloured by pace (ADR-054)."""
    if a is None:
        return
    runs = a.runs()
    low, high = PACE_ALONG_CHANCE
    print(
        f"  Pace along the way ({a.window_m:.0f} m around each 50 m, against this "
        f"hike's own average for its terrain; usual {low:.2f}-{high:.2f}):",
        file=out,
    )
    if a.window_m != PACE_WINDOW_M:
        print("    No usual range for this window: not classified.", file=out)
        return
    for pace in ("slower", "faster"):
        kms = [_km_range(s, e) for p, s, e in runs if p == pace]
        text = (
            f"{a.distance_m(pace) / 1000:.2f} km, at km {', '.join(kms)}"
            if kms
            else "nowhere"
        )
        print(f"    {pace.capitalize()}: {text}", file=out)


def _km_range(start_m: float, end_m: float) -> str:
    """km with one decimal, or two where one would show a short stretch
    as 3.5-3.5."""
    one = f"{start_m / 1000:.1f}-{end_m / 1000:.1f}"
    a, b = one.split("-")
    return one if a != b else f"{start_m / 1000:.2f}-{end_m / 1000:.2f}"


def _climb(metres: float, sign: str) -> str:
    """Whole metres with a sign, never "-0"."""
    m = round(metres)
    return f"{sign}{m}" if m else "0"


def same_line(v: SameLineView, out: TextIO) -> None:
    """An activity and the walks of its line, stretch by stretch (ADR-034)."""
    print(record_line(v.record), file=out)
    c, lp = v.comparison, v.params
    if c is None or len(c.walks) < 2:
        print(
            f"  No comparison: {v.unknown_reason} (checked "
            f"{v.activities_compared} other activities; both ways at least "
            f"{lp.min_share:.0%} within {lp.max_distance_m:g} m).",
            file=out,
        )
    if c is not None and len(c.walks) >= 2:
        series = "recorded" if v.dem is None else f"DEM {v.dem.dataset_id}"
        print(
            f"  Walks of this line (calculated; elevation: {series}), "
            f"{len(c.stretches)} stretches:",
            file=out,
        )
        for st in c.stretches:
            updown = (
                "-"
                if st.ascent_m is None or st.descent_m is None
                else f"{_climb(st.ascent_m, '+')} / {_climb(st.descent_m, '-')} m"
            )
            print(
                f"    {st.index + 1}  {st.start_distance_m / 1000:5.1f}-"
                f"{st.end_distance_m / 1000:.1f} km  {updown}",
                file=out,
            )
        ref_moving = {x.index: x.moving_s for x in c.walks[0].stretches}
        for w in c.walks:
            r = v.walks[w.track_id]
            date = (
                "undated"
                if r.started_at_utc is None
                else f"{r.started_at_utc:%Y-%m-%d}"
            )
            role = (
                "this activity"
                if w.track_id == v.record.id
                else f"{'other way round' if w.reversed else 'same way'}, "
                f"{w.score:.0%} shared"
            )
            print(
                f"  #{w.track_id} {r.name or '(no name)'} ({date}; {role}): "
                f"moving {hm(w.moving_s)}, outside the line {hm(w.outside_moving_s)}",
                file=out,
            )
            for x in w.stretches:
                factor = "-" if x.speed_factor is None else f"x{x.speed_factor:.2f}"
                vs = ""
                if x.vs_reference_s is not None:
                    # From the times as shown (hm), so the difference adds up.
                    ref = ref_moving[x.index]
                    minutes = round(x.moving_s / 60) - round(ref / 60)
                    vs = (
                        "  same time as this activity"
                        if minutes == 0
                        else f"  {abs(minutes)} min "
                        f"{'slower' if minutes > 0 else 'faster'} than this activity"
                    )
                    if x.beyond_chance:
                        vs += " (beyond chance)"
                print(
                    f"    {x.index + 1}  moving {hm(x.moving_s):>6}, not moving "
                    f"{hm(x.not_moving_s):>6}, covered {x.coverage:4.0%}  {factor}{vs}",
                    file=out,
                )
        print(
            "  Speed factor: DIN 33466 standard moving time for the stretch in the "
            "walk's direction / its moving time; unknown below "
            f"{lp.min_coverage:.0%} covered. It shows where, not why.",
            file=out,
        )
    for lo in v.left_out:
        print(f"  left out: #{lo.track_id} {lo.name or ''}: {lo.reason}", file=out)


SPREAD_WORDS = {"close": "Close", "apart": "Apart", "far": "Far apart"}


def methods_along(v: MethodsAlongView, out: TextIO) -> None:
    """The duration methods along one hike (ADR-054): the text twin of the
    map's hour marks and colours, and of the chart against DIN 33466."""
    print(record_line(v.record), file=out)
    a = v.along
    if a is None:
        print(f"  Methods along the way unknown: {v.unknown_reason}.", file=out)
        return
    series = "recorded" if v.dem is None else f"DEM {v.dem.dataset_id}"
    print(
        f"  Duration methods along the way (estimated; elevation: {series}; "
        "each method's own published speeds, no breaks):",
        file=out,
    )
    rows = [(SCENARIO_METHODS[m.method].label, m) for m in a.methods]
    if a.recorded is not None:
        rows.append(("Recorded moving time", a.recorded))
    width = max(len(label) for label, _ in rows)
    for label, m in rows:
        marks = ", ".join(f"{d / 1000:.1f}" for d in m.hour_marks_m)
        hours = f"  full hours at km {marks}" if marks else ""
        print(f"    {label:<{width}}  {hm(m.moving_s[-1]):>8}{hours}", file=out)
    for name, reason in a.left_out:
        print(f"    {SCENARIO_METHODS[name].label}: left out ({reason}).", file=out)
    close, far = SPREAD_CLASSES
    print(
        "  How far apart, per kilometre (slowest method's time over the "
        f"fastest's; close below {close:g}, far from {far:g}):",
        file=out,
    )
    runs = a.spread_runs()
    for spread, word in SPREAD_WORDS.items():
        kms = [_km_range(s, e) for c, s, e in runs if c == spread]
        print(f"    {word}: {'km ' + ', '.join(kms) if kms else 'nowhere'}", file=out)
    print(
        "  The methods are published rules of thumb: where they differ shows "
        "where their rules differ, not which one is right for you.",
        file=out,
    )


def replay(v: ReplayView, out: TextIO) -> None:
    """The recorded clock along the way (ADR-054): the text twin of the
    page's replay."""
    print(record_line(v.record), file=out)
    r = v.replay
    if r is None:
        print(f"  Replay unknown: {v.unknown_reason}.", file=out)
        return
    print(
        f"  The walk's clock (recorded): elapsed {hm(r.total_elapsed_s)}, "
        f"moving {hm(r.moving_s[-1])}",
        file=out,
    )
    if r.kilometres:
        print("    km     elapsed    moving", file=out)
        for d, elapsed, moving in r.kilometres:
            print(f"    {d / 1000:<5.0f} {hm(elapsed):>8}  {hm(moving):>8}", file=out)
    print(f"  Stops of {STOP_MIN_S / 60:.0f} min or more:", file=out)
    for s in r.stops:
        kind = "recording gap" if s.gap else "stop"
        print(
            f"    at km {s.distance_m / 1000:.2f} after {hm(s.start_elapsed_s)}: "
            f"{hm(s.duration_s)} ({kind})",
            file=out,
        )
    if not r.stops:
        print("    none", file=out)
