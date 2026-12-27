"""The duration methods along one hike (Phase 24.3, ADR-054)."""

from typing import Any

from alpha.application.methods_along import MethodsAlongView
from alpha.domain.methods_along import (
    REFERENCE_METHOD,
    SPREAD_CLASSES,
    MethodAlong,
    MethodsAlong,
)
from alpha.domain.scenarios import SCENARIO_METHODS
from alpha.report.common import (
    REPORT_FORMAT_VERSION,
    _round,
    elevation_series_report,
    stored_track_ref,
)

METHODS_ALONG_NOTES = (
    "Each method's moving time from the start is the method applied to the "
    "way up to every 50 m, with its own published speeds (DIN 33466 with its "
    "standard speeds); breaks are not included.",
    "How far the methods are apart in a kilometre is the slowest method's "
    "time for that kilometre on its own over the fastest's. On flat ground "
    "their speeds alone (4 to 5 km/h) give about 1.3; their rules differ "
    "most on descents.",
    "The methods are published rules of thumb: where they differ shows where "
    "their rules differ, not which one is right for you.",
)
RECORDED_NOTE = (
    "The recorded line is your moving time, with stops left out as in the methods."
)


def _series(m: MethodAlong, reference: tuple[float, ...] | None) -> dict[str, Any]:
    return {
        "moving_s": [round(v, 0) for v in m.moving_s],
        "minus_reference_s": None
        if reference is None
        else [round(v - r, 0) for v, r in zip(m.moving_s, reference, strict=True)],
        "hour_marks_m": [round(d, 1) for d in m.hour_marks_m],
    }


def _along(a: MethodsAlong) -> dict[str, Any]:
    ref = a.method(REFERENCE_METHOD)
    reference = None if ref is None else ref.moving_s
    return {
        "distances_m": [round(d, 1) for d in a.distances_m],
        "reference_method": None if ref is None else REFERENCE_METHOD,
        "methods": [
            {
                "method": m.method,
                "label": SCENARIO_METHODS[m.method].label,
                "provenance": "estimated",
                **_series(m, reference),
            }
            for m in a.methods
        ],
        "left_out": [{"method": name, "reason": why} for name, why in a.left_out],
        "recorded": None
        if a.recorded is None
        else {"provenance": "recorded", **_series(a.recorded, reference)},
        "spread_classes": list(SPREAD_CLASSES),
        "kilometres": [
            {
                "start_distance_m": round(k.start_distance_m, 1),
                "end_distance_m": round(k.end_distance_m, 1),
                "ratio": _round(k.ratio, 3),
                "spread": k.spread,
                "fastest": k.fastest,
                "slowest": k.slowest,
            }
            for k in a.kilometres
        ],
    }


def methods_along_report(view: MethodsAlongView) -> dict[str, Any]:
    """Every duration method along a plan or an activity (estimated), with
    an activity's recorded moving time. Distances and times only."""
    r, a = view.record, view.along
    notes = list(METHODS_ALONG_NOTES)
    if a is not None and a.recorded is not None:
        notes.append(RECORDED_NOTE)
    return {
        "format_version": REPORT_FORMAT_VERSION,
        "track": stored_track_ref(r.id, r.source_filename, r.planned_track_id),
        "provenance": "estimated",
        "analysis": {
            "algorithm_version": view.analysis.algorithm_version,
            "params_hash": view.analysis.params_hash,
        },
        "elevation_series": elevation_series_report(view.dem),
        "unknown_reason": view.unknown_reason,
        "along": None if a is None else _along(a),
        "notes": notes,
    }
