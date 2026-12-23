"""Plain text for the comparison of two tracks."""

from typing import TextIO

from alpha.application.tracks import (
    TrackComparison,
)
from alpha.cli.render.common import _signed, hm, km, m
from alpha.cli.render.tracks import (
    _band_name,
    _climb_text,
    attribution,
    elevation_line,
    record_line,
)
from alpha.domain.comparison import MetricDelta
from alpha.domain.profile import UNKNOWN_BAND

# --- comparison ---------------------------------------------------------------------

_METRIC_LABELS: dict[str, tuple[str, str]] = {
    "distance_m": ("Distance", "km"),
    "distance_3d_m": ("Distance 3D", "km"),
    "ascent_m": ("Ascent", "m"),
    "descent_m": ("Descent", "m"),
    "min_elevation_m": ("Lowest point", "m"),
    "max_elevation_m": ("Highest point", "m"),
    "elapsed_time_s": ("Elapsed time", "h"),
    "moving_time_s": ("Moving time", "h"),
}


def _value(value: float | None, fmt: str) -> str:
    return {"km": km, "m": m, "h": hm}[fmt](value)


def _metric_row(d: MetricDelta) -> str:
    label, fmt = _METRIC_LABELS[d.metric]
    ratio = f"{d.ratio:.2f}" if d.ratio is not None else "-"
    flag = "  *" if d.material else ""
    return (
        f"  {label:<15}{_value(d.a, fmt):>11}{_value(d.b, fmt):>11}"
        f"{_signed(d.delta, fmt):>12}{ratio:>8}{flag}"
    )


def comparison(c: TrackComparison, out: TextIO) -> None:
    r = c.result
    print(f"A = {record_line(c.a)}", file=out)
    print(f"B = {record_line(c.b)}", file=out)
    print(f"algorithm {r.algorithm_version}, params {r.params_hash[:12]}", file=out)
    print(f"A {elevation_line(c.dem_a)}", file=out)
    print(f"B {elevation_line(c.dem_b)}", file=out)
    print(file=out)
    print(f"  {'Metric':<15}{'A':>11}{'B':>11}{'B - A':>12}{'B / A':>8}", file=out)
    for d in r.metrics:
        print(_metric_row(d), file=out)
    if any(d.material for d in r.metrics):  # the legend only with a mark
        print("  * large difference (a display hint, not a verdict)", file=out)

    print(file=out)
    print(f"  {'Gradient band':<15}{'A':>11}{'B':>11}{'B - A':>12}", file=out)
    for band in r.bands:
        if band.band == UNKNOWN_BAND and band.a_m == 0 and band.b_m == 0:
            continue
        flag = "  *" if band.material else ""
        print(
            f"  {_band_name(band.band):<15}{km(band.a_m):>11}{km(band.b_m):>11}"
            f"{_signed(band.delta_m, 'km'):>12}{flag}",
            file=out,
        )

    print(file=out)
    for title, a_climb, b_climb in (
        ("Biggest climb", r.biggest_climb_a, r.biggest_climb_b),
        ("Steepest climb", r.steepest_climb_a, r.steepest_climb_b),
    ):
        print(f"  {title}", file=out)
        print(f"    A  {_climb_text(a_climb) if a_climb else 'none'}", file=out)
        print(f"    B  {_climb_text(b_climb) if b_climb else 'none'}", file=out)

    print(file=out)
    print("  Notes", file=out)
    for note in r.notes:
        print(f"    - {note}", file=out)
    attribution([c.dem_a, c.dem_b], out)
