"""Published duration methods beside DIN 33466 (Phase 19.2, ADR-046).

Expected values are computed by hand from the published rules.
"""

import math

import numpy as np
import pytest

from alpha.domain.analysis import Analysis, analyse
from alpha.domain.scenarios import (
    DIN_33466_STANDARD,
    SCENARIO_METHODS,
    AssumptionSource,
    ScenarioInputError,
    ScenarioInputs,
    _fit_to_total,
    din_assumptions,
    implied_speed_multiplier,
    method_inputs,
    naismith_langmuir_breakdown,
    run_scenarios,
    swiss_breakdown,
    tobler_breakdown,
)
from tests.helpers import line_track

A = DIN_33466_STANDARD
OTHERS = ("naismith_langmuir", "tobler", "swiss")

# --- Swiss hiking trails rule of thumb ---------------------------------------------
# 12 km with 400 m up (the Schweizer Wanderwege example): 3 h + 1 h = 4 h.
# Another 200 m down adds 15 min.


def test_swiss_example_from_the_source() -> None:
    b = swiss_breakdown(ScenarioInputs(12000.0, 400.0, 0.0), A)
    assert b.horizontal_s == pytest.approx(3 * 3600)
    assert b.vertical_s == pytest.approx(3600)
    assert b.moving_s == pytest.approx(4 * 3600)
    down = swiss_breakdown(ScenarioInputs(12000.0, 400.0, 200.0), A)
    assert down.moving_s == pytest.approx(4 * 3600 + 15 * 60)


# --- Naismith with Langmuir's corrections ------------------------------------------
# 10 km, 600 m up: 2 h + 1 h = 10800 s. Descents, per 300 m (2 s per metre):
#   1000 m long, -100 m: atan(0.1) = 5.7 deg, gentle -> -200 s
#    200 m long, -100 m: atan(0.5) = 26.6 deg, steep -> +200 s
#   2000 m long, -100 m: atan(0.05) = 2.9 deg, below 5 deg -> 0
NAISMITH = ScenarioInputs(
    11000.0,
    600.0,
    300.0,
    steps=((7800.0, 600.0), (1000.0, -100.0), (200.0, -100.0), (2000.0, -100.0)),
)


def test_naismith_langmuir_by_hand() -> None:
    b = naismith_langmuir_breakdown(NAISMITH, A)
    assert b.horizontal_s == pytest.approx(11000 / 5000 * 3600)
    assert b.vertical_s == pytest.approx(3600 - 200 + 200 + 0)
    assert b.moving_s == pytest.approx(b.horizontal_s + b.vertical_s)


def test_naismith_gentle_descent_only_is_shorter_than_flat() -> None:
    gentle = ScenarioInputs(3000.0, 0.0, 300.0, steps=((3000.0, -300.0),))
    b = naismith_langmuir_breakdown(gentle, A)  # atan(0.1) = 5.7 deg
    assert b.moving_s == pytest.approx(3000 / 5000 * 3600 - 600)


# --- Tobler ---------------------------------------------------------------------------
# W = 6 exp(-3.5 |s + 0.05|) km/h: at s = -0.05, 6 km/h -> 1000 m in 600 s;
# on the flat 600 * e^0.175 s per km.


def test_tobler_by_hand() -> None:
    fastest = ScenarioInputs(1000.0, 0.0, 50.0, steps=((1000.0, -50.0),))
    assert tobler_breakdown(fastest, A).moving_s == pytest.approx(600.0)
    flat = ScenarioInputs(1000.0, 0.0, 0.0, steps=((1000.0, 0.0),))
    assert tobler_breakdown(flat, A).moving_s == pytest.approx(600 * math.exp(0.175))
    # Flat without a profile: the same, from the totals.
    bare = ScenarioInputs(1000.0, 0.0, 0.0)
    assert tobler_breakdown(bare, A).moving_s == pytest.approx(600 * math.exp(0.175))


def test_tobler_steep_climb_is_slow() -> None:
    climb = ScenarioInputs(1000.0, 300.0, 0.0, steps=((1000.0, 300.0),))
    expected = 1000 / (6000 * math.exp(-3.5 * 0.35)) * 3600
    assert tobler_breakdown(climb, A).moving_s == pytest.approx(expected)


# --- all methods ----------------------------------------------------------------------


@pytest.mark.parametrize("name", OTHERS)
def test_speed_multiplier_divides_every_time(name: str) -> None:
    breakdown = SCENARIO_METHODS[name].breakdown
    one = breakdown(NAISMITH, A, 1.0)
    two = breakdown(NAISMITH, A, 2.0)
    assert two.moving_s == pytest.approx(one.moving_s / 2)
    assert two.horizontal_s == pytest.approx(one.horizontal_s / 2)


@pytest.mark.parametrize("name", ("naismith_langmuir", "tobler"))
def test_profile_methods_need_the_profile(name: str) -> None:
    with pytest.raises(ScenarioInputError):
        SCENARIO_METHODS[name].breakdown(ScenarioInputs(5000.0, 300.0, 300.0), A, 1.0)


def hill() -> Analysis:
    return analyse(
        line_track(
            5.0,
            6000.0,
            lambda d: 1000 + 400 * np.sin(np.pi * d / 6000),
            seconds_per_point=4.0,
        )
    )


@pytest.mark.parametrize("name", OTHERS)
def test_on_a_route_slower_is_never_shorter_and_the_timeline_ends_at_the_total(
    name: str,
) -> None:
    result = run_scenarios(hill(), din_assumptions(break_s=600), method=name)
    by_speed = sorted(result.scenarios, key=lambda s: s.speed_multiplier)
    totals = [s.estimated_duration_s for s in by_speed]
    assert totals == sorted(totals, reverse=True)
    assert all(s.breakdown.break_s == 600 for s in result.scenarios)
    end = result.timeline[-1].moving_s
    assert end == pytest.approx(tuple(s.breakdown.moving_s for s in result.scenarios))
    assert result.assumptions.label == SCENARIO_METHODS[name].label
    assert any("published method" in n for n in result.uncertainty_notes)


@pytest.mark.parametrize("name", OTHERS)
def test_typed_or_fitted_din_speeds_are_refused(name: str) -> None:
    typed = din_assumptions(horizontal_speed_m_h=5000.0)
    assert typed.source is AssumptionSource.USER
    with pytest.raises(ScenarioInputError, match="own published speeds"):
        run_scenarios(hill(), typed, method=name)


def test_method_inputs_add_up_to_the_totals() -> None:
    analysis = hill()
    inputs = method_inputs(analysis)
    assert sum(length for length, _ in inputs.steps) == pytest.approx(inputs.distance_m)
    assert sum(c for _, c in inputs.steps if c > 0) == pytest.approx(inputs.ascent_m)
    assert -sum(c for _, c in inputs.steps if c < 0) == pytest.approx(inputs.descent_m)


def test_a_shortfall_is_spread_by_length_and_an_excess_scaled_down() -> None:
    # Bins showing 3 m of ascent on a route with 7 m: the 4 m the bins miss
    # go 1 m to each of four equal bins. Bins showing 8 m on a route with 4 m
    # are halved.
    assert _fit_to_total([0.0, 2.0, 0.0, 1.0], [50.0] * 4, 7.0) == [1.0, 3.0, 1.0, 2.0]
    assert _fit_to_total([2.0, 0.0, 6.0], [50.0, 25.0, 50.0], 4.0) == [1.0, 0.0, 3.0]
    assert _fit_to_total([0.0, 0.0], [50.0, 50.0], 0.0) == [0.0, 0.0]


def test_dips_inside_the_bins_do_not_become_cliffs() -> None:
    # A steady 15 % climb with 4 m waves every 40 m (UX session 2026-12-27):
    # the hysteresis counts the dips as descent, while almost every 50 m bin
    # still rises. Multiplying the few falling bins up to that descent made
    # them steeper than 100 %, and Tobler refused the walk.
    analysis = analyse(
        line_track(
            2.0,
            3000.0,
            lambda d: 1000 + 0.15 * d + 4 * np.sin(2 * np.pi * d / 40),
            seconds_per_point=2.0,
        )
    )
    s = analysis.summary
    assert s.ascent_m is not None and s.descent_m is not None
    assert s.descent_m > 50  # the dips are counted
    inputs = method_inputs(analysis)
    full = [
        (length, c) for length, c in inputs.steps if length >= 25
    ]  # not the 4 cm end
    steepest = max(abs(c / length) for length, c in full)
    assert steepest < 0.35  # a bin rises at most 7.5 + 8 m over 50 m
    assert sum(c for _, c in inputs.steps) == pytest.approx(s.ascent_m - s.descent_m)
    result = run_scenarios(analysis, A, method="tobler")
    assert result.scenarios


@pytest.mark.parametrize("name", ("din33466", *OTHERS))
def test_implied_multiplier_reproduces_the_observed_time(name: str) -> None:
    inputs = method_inputs(hill())
    baseline = SCENARIO_METHODS[name].breakdown(inputs, A, 1.0).moving_s
    k = implied_speed_multiplier(inputs, A, baseline / 1.25, name)
    assert k == pytest.approx(1.25)
