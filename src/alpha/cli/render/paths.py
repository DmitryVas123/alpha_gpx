"""Plain text for path type and surface."""

from typing import TextIO

from alpha.application.paths import (
    PathComparisonView,
    PathView,
)


def _metres_line(label: str, d: dict[str, float], total: float) -> str:
    parts = (
        [f"{k} {v / 1000:.2f} km ({v / total:.0%})" for k, v in d.items()]
        if total
        else []
    )
    return f"  {label:<10}" + (", ".join(parts) if parts else "-")


def paths(v: PathView, out: TextIO) -> None:
    t = v.total
    regions = ", ".join(r["id"] for r in v.source.get("regions", []))
    print(
        f"Path type and surface as mapped in OpenStreetMap ({regions}; "
        f"match within {v.params.max_distance_m:g} m)",
        file=out,
    )
    print(
        f"  matched {t.matched_m / 1000:.2f} km, "
        f"unmatched {t.unmatched_m / 1000:.2f} km, "
        f"not covered {t.not_covered_m / 1000:.2f} km of {t.total_m / 1000:.2f} km",
        file=out,
    )
    print(_metres_line("type", t.by_category_m, t.matched_m), file=out)
    print(_metres_line("surface", t.by_surface_group_m, t.matched_m), file=out)
    if v.sections:
        print("  Climb sections:", file=out)
    for c, s in v.sections:
        top = next(iter(s.by_category_m), "-")
        group = next(iter(s.by_surface_group_m), "-")
        print(
            f"    {c.direction:<4} km {c.start_distance_m / 1000:5.2f}-"
            f"{c.end_distance_m / 1000:5.2f}: mostly {top}, {group}; "
            f"unmatched {s.unmatched_m / 1000:.2f} km",
            file=out,
        )
    print(
        "  As mapped by OpenStreetMap contributors. Not a difficulty or safety rating.",
        file=out,
    )


def path_comparison(v: PathComparisonView, out: TextIO) -> None:
    a, b = v.comparison.a, v.comparison.b
    print(
        f"Path type and surface as mapped in OpenStreetMap: B #{v.b.record.id} "
        f"against A #{v.a.record.id} (match within {v.a.params.max_distance_m:g} m)",
        file=out,
    )

    def share(m: float, total: float) -> str:
        return f"{m / total:4.0%}" if total else "   -"

    for label, s in (("A", a), ("B", b)):
        print(
            f"  {label}: matched {s.matched_m / 1000:.2f} km, unmatched "
            f"{s.unmatched_m / 1000:.2f} km, not covered "
            f"{s.not_covered_m / 1000:.2f} km of {s.total_m / 1000:.2f} km",
            file=out,
        )
    for title, rows in (
        ("type", v.comparison.by_category),
        ("surface", v.comparison.by_surface_group),
    ):
        print(f"  {title:<10}{'A':>15}{'B':>15}{'B - A':>11}", file=out)
        for r in rows:
            print(
                f"    {r.key:<8}{r.a_m / 1000:7.2f} km {share(r.a_m, a.total_m)}"
                f"{r.b_m / 1000:7.2f} km {share(r.b_m, b.total_m)}"
                f"{r.delta_m / 1000:+8.2f} km",
                file=out,
            )
    print(
        "  Shares are of each track's length. As mapped by OpenStreetMap "
        "contributors. Not a difficulty or safety rating.",
        file=out,
    )
