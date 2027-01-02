"""The duration methods along one hike (Phase 24.3, ADR-054).

The hike of ``test_pacing``: 9 km, the first third up 10 %, the middle flat,
the last third down 10 % (5.7 degrees, Langmuir's gentle band), walked at
the DIN 33466 standard time of each third (4950 s, 2700 s, 3780 s).

Each method from the start to the end, by hand:

-   DIN 33466: h = 9 km / 4 km/h = 8100 s, v = 300 m / 300 m/h + 300 m /
    500 m/h = 5760 s; max + min / 2 = 10980 s. At the top (3 km): h = 2700,
    v = 3600, so 3600 + 1350 = 4950 s. The first hour on the climb, where
    v rules: d (1 / 3000 + 1 / 8000) h = 1 h, d = 2181.8 m.
-   Naismith-Langmuir: 9 km / 5 km/h = 6480 s, + 300 m / 600 m/h = 1800 s,
    - 10 min per 300 m on the gentle descent = 600 s: 7680 s.
-   Tobler: 6 exp(-3.5 |s + 0.05|) km/h, 3.549 km/h up (3043 s for 3 km),
    5.036 km/h on the flat and on the 10 % descent (2144.6 s each):
    7332 s.
-   Swiss: 15 min per km (8100 s) + 15 min per 100 m up (2700 s) + 15 min
    per 200 m down (1350 s): 12150 s. Its hours: 30 min per km up, so
    2 km; then 15 min per km flat, 5 km; then 22.5 min per km, 8 km.

Per kilometre on its own (s): up 10 % DIN 1650, Naismith 1320, Tobler
1014, Swiss 1800 (1800 / 1014 = 1.775, apart); flat DIN and Swiss 900,
Naismith 720, Tobler 715 (1.259, close); down 10 % DIN 1260, Naismith
720 - 200 = 520, Tobler 715, Swiss 1350 (1350 / 520 = 2.596, far).
"""

import numpy as np
import pytest

from alpha.domain.analysis import AnalysisParams, analyse
from alpha.domain.methods_along import (
    SPREAD_CLASSES,
    MethodsAlong,
    hour_marks,
    methods_along,
    spread_class,
)
from alpha.domain.track import Track
from tests.helpers import DEG_PER_METRE, LAT0, make_track
from tests.unit.test_pacing import hike

REL = 2e-3


def along(track: Track, recorded: bool = True) -> MethodsAlong:
    a = methods_along(analyse(track, AnalysisParams()), track if recorded else None)
    assert a is not None
    return a


def end(a: MethodsAlong, method: str) -> float:
    m = a.method(method)
    assert m is not None
    return m.moving_s[-1]


def test_each_method_from_the_start_to_the_end() -> None:
    a = along(hike())
    assert [m.method for m in a.methods] == [
        "din33466",
        "naismith_langmuir",
        "tobler",
        "swiss",
    ]
    assert a.left_out == ()
    assert len(a.distances_m) == len(a.methods[0].moving_s) == 182  # 0 + 181 bins
    assert a.distances_m[0] == 0 and a.distances_m[60] == pytest.approx(3000)
    assert end(a, "din33466") == pytest.approx(10980, rel=REL)
    assert end(a, "naismith_langmuir") == pytest.approx(7680, rel=REL)
    assert end(a, "tobler") == pytest.approx(7332, rel=REL)
    assert end(a, "swiss") == pytest.approx(12150, rel=REL)
    din = a.method("din33466")
    assert din is not None and din.moving_s[60] == pytest.approx(4950, rel=REL)
    # Every method's time from the start only grows.
    for m in a.methods:
        assert all(b >= x for x, b in zip(m.moving_s, m.moving_s[1:], strict=False))


def test_full_hours_along_the_way() -> None:
    a = along(hike())
    din, swiss = a.method("din33466"), a.method("swiss")
    assert din is not None and swiss is not None
    assert len(din.hour_marks_m) == 3  # 10980 s
    assert din.hour_marks_m[0] == pytest.approx(2181.8, rel=REL)
    assert swiss.hour_marks_m == pytest.approx((2000, 5000, 8000), rel=REL)


def test_recorded_moving_time_of_an_activity_only() -> None:
    a = along(hike())
    assert a.recorded is not None and a.recorded.method == "recorded"
    assert a.recorded.moving_s[-1] == pytest.approx(4950 + 2700 + 3780, rel=REL)
    # Walked at DIN's time per third: its first hour lies where the climb's
    # 3.3 s per 2 m reach 3600 s.
    assert a.recorded.hour_marks_m[0] == pytest.approx(3600 / 3.3 * 2, rel=REL)
    assert along(hike(), recorded=False).recorded is None
    assert along(hike(with_time=False)).recorded is None


def test_how_far_apart_in_each_kilometre() -> None:
    a = along(hike())
    assert len(a.kilometres) == 9  # the 0.2 m tail joins the last kilometre
    up, flat, down = a.kilometres[0], a.kilometres[4], a.kilometres[7]
    assert up.ratio == pytest.approx(1800 / 1014.4, rel=REL)
    assert (up.spread, up.fastest, up.slowest) == ("apart", "tobler", "swiss")
    assert flat.ratio == pytest.approx(900 / 714.9, rel=REL)
    assert flat.spread == "close" and flat.fastest == "tobler"
    assert down.ratio == pytest.approx(1350 / 520, rel=REL)
    assert (down.spread, down.fastest, down.slowest) == (
        "far",
        "naismith_langmuir",
        "swiss",
    )
    # The flat kilometre after the climb, on its own: DIN's time from the
    # start grows there by only 450 s, its time for the kilometre is 900 s.
    assert a.kilometres[3].spread == "close"
    runs = a.spread_runs()
    assert [(s, round(f), round(t)) for s, f, t in runs] == [
        ("apart", 0, 3000),
        ("close", 3000, 6000),
        ("far", 6000, 9000),
    ]


def test_spread_classes() -> None:
    close, far = SPREAD_CLASSES
    assert spread_class(None) is None
    assert spread_class(close - 0.01) == "close"
    assert spread_class(close) == "apart"
    assert spread_class(far) == "far"


def test_hour_marks_with_a_stop() -> None:
    # 1 h reached exactly at a point, then a stop (no moving time): the mark
    # is where the hour is first reached.
    distances = (0.0, 1000.0, 2000.0, 3000.0)
    assert hour_marks(distances, (0.0, 3600.0, 3600.0, 5400.0)) == (1000.0,)
    assert hour_marks(distances, (0.0, 1800.0, 5400.0, 7200.0)) == (1500.0, 3000.0)
    assert hour_marks(distances, (0.0, 600.0, 900.0, 1200.0)) == ()


def test_unknown_without_elevation() -> None:
    track = hike(with_ele=False)
    assert methods_along(analyse(track, AnalysisParams()), track) is None


def test_tobler_left_out_on_a_profile_steeper_than_100_percent() -> None:
    north = np.arange(0.0, 2000.0 + 1e-9, 2.0)
    ele = 1000 + np.clip(north - 1000, 0, 60) * 1.2  # 72 m up in 60 m
    track = make_track(LAT0 + north * DEG_PER_METRE, None, ele)
    a = along(track)
    assert [m.method for m in a.methods] == ["din33466", "naismith_langmuir", "swiss"]
    assert [name for name, _ in a.left_out] == ["tobler"]
    assert "Tobler" in a.left_out[0][1]
    assert all(k.fastest != "tobler" for k in a.kilometres)
