"""Plain text for the weather of a past activity."""

from typing import TextIO

from alpha.application.weather import WeatherView
from alpha.cli.render.tracks import record_line
from alpha.report import (
    WEATHER_NOTES,
)


def weather(view: WeatherView, *, asked: bool, out: TextIO) -> None:
    """Stored weather of an activity, or what a lookup would send."""
    q, s, w = view.request, view.summary, view.stored
    print(record_line(view.record), file=out)
    if w is None or s is None:
        days = (
            q.first_date.isoformat()
            if q.first_date == q.last_date
            else f"{q.first_date.isoformat()} to {q.last_date.isoformat()}"
        )
        print(
            f"No weather stored. A lookup sends a location snapped to a "
            f"{q.grid_deg:g} degree grid (about 11 km) and the UTC date(s) {days} "
            "to archive-api.open-meteo.com; never the track.",
            file=out,
        )
        if not asked:
            print("Nothing contacted yet. Repeat with --yes.", file=out)
        return

    def value(v: float | None, unit: str, digits: int = 1) -> str:
        return "unknown" if v is None else f"{v:.{digits}f} {unit}"

    print(
        f"Weather during the activity ({s.hours} hours, estimated, grid cell "
        f"about 11 km):",
        file=out,
    )
    print(
        f"  temperature   {value(s.temperature_min_c, 'C')} to "
        f"{value(s.temperature_max_c, 'C')} (mean {value(s.temperature_mean_c, 'C')})",
        file=out,
    )
    wet = "" if s.wet_hours is None else f" ({s.wet_hours} hours with >= 0.1 mm)"
    print(f"  precipitation {value(s.precipitation_mm, 'mm')}{wet}", file=out)
    print(f"  snowfall      {value(s.snowfall_cm, 'cm')}", file=out)
    print(
        f"  wind          up to {value(s.wind_max_m_s, 'm/s')}, gusts up to "
        f"{value(s.gusts_max_m_s, 'm/s')}",
        file=out,
    )
    if w.cell_elevation_m is not None:
        print(f"  grid cell elevation {w.cell_elevation_m:.0f} m", file=out)
    print(f"  {w.attribution}", file=out)
    for note in WEATHER_NOTES:
        print(f"  {note}", file=out)
