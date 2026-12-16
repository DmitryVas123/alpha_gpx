"""Weather of a past activity (Phase 12.3, ADR-029)."""

from datetime import UTC, datetime
from typing import Any

from alpha.application.weather import WeatherView
from alpha.report.common import REPORT_FORMAT_VERSION, _iso, _round, stored_track_ref
from alpha.weather import HOST as WEATHER_HOST
from alpha.weather import LICENCE_URL as WEATHER_LICENCE_URL
from alpha.weather import SOURCE_URL as WEATHER_SOURCE_URL

# --- weather of a past activity (Phase 12.3, ADR-029) -------------------------------

WEATHER_NOTES = (
    "Reanalysis: modelled weather for a grid cell of about 11 km around the "
    "track, at the cell's own elevation. Weather on the trail can differ, "
    "most of all in the mountains.",
    "ALPHA shows the weather of a past activity only. It gives no forecast "
    "and does not judge conditions; the values are not used in any other "
    "calculation.",
)


def weather_report(view: WeatherView) -> dict[str, Any]:
    """Stored weather of an activity, summarised over its time window. No
    coordinates: the coarse location that was sent is not kept."""
    r, q, w, s = view.record, view.request, view.stored, view.summary
    hours: list[dict[str, Any]] = []
    if w is not None and s is not None:
        h = w.hourly
        first = s.start_utc_s - 3600
        last = s.end_utc_s + 3600
        hours = [
            {
                "time_utc": _iso(datetime.fromtimestamp(t, UTC)),
                "temperature_c": _round(h.temperature_c[i], 1),
                "precipitation_mm": _round(h.precipitation_mm[i], 1),
                "snowfall_cm": _round(h.snowfall_cm[i], 2),
                "wind_speed_m_s": _round(h.wind_speed_m_s[i], 1),
                "wind_gusts_m_s": _round(h.wind_gusts_m_s[i], 1),
            }
            for i, t in enumerate(h.time_utc_s)
            if first <= t <= last
        ]
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "track": stored_track_ref(r.id, r.source_filename, r.planned_track_id),
        "request": {
            "host": WEATHER_HOST,
            "first_date": q.first_date.isoformat(),
            "last_date": q.last_date.isoformat(),
            "grid_deg": q.grid_deg,
        },
        "stored": w is not None,
        "source": None
        if w is None
        else {
            "name": w.source,
            "model": w.model,
            "attribution": w.attribution,
            "url": WEATHER_SOURCE_URL,
            "licence_url": WEATHER_LICENCE_URL,
            "retrieved_at_utc": _iso(w.retrieved_at_utc),
            "cell_elevation_m": _round(w.cell_elevation_m, 0),
        },
        "provenance": "estimated",
        "summary": None
        if s is None
        else {
            "start_utc": _iso(datetime.fromtimestamp(s.start_utc_s, UTC)),
            "end_utc": _iso(datetime.fromtimestamp(s.end_utc_s, UTC)),
            "hours": s.hours,
            "temperature_min_c": _round(s.temperature_min_c, 1),
            "temperature_max_c": _round(s.temperature_max_c, 1),
            "temperature_mean_c": _round(s.temperature_mean_c, 1),
            "precipitation_mm": _round(s.precipitation_mm, 1),
            "wet_hours": s.wet_hours,
            "snowfall_cm": _round(s.snowfall_cm, 1),
            "wind_max_m_s": _round(s.wind_max_m_s, 1),
            "gusts_max_m_s": _round(s.gusts_max_m_s, 1),
        },
        "hourly": hours,
        "notes": list(WEATHER_NOTES),
    }
