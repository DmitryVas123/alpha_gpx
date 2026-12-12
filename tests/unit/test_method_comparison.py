"""Comparison of the published duration methods on recorded hikes (Phase 19.3).

Expected values are worked out by hand from the reference times given."""

import math

import pytest

from alpha.domain.scenarios import (
    DIN_33466_STANDARD,
    SCENARIO_METHODS,
    ScenarioInputError,
    ScenarioInputs,
)
from alpha.modelling import (
    ActivitySample,
    BaselineParams,
    FitStatus,
    MethodComparison,
    MethodError,
    MethodSample,
    compare_methods,
    fit_speed_multiplier,
    method_reference_times,
)

HOUR = 3600.0


def sample(group: int, moving_s: float = HOUR, **km: float) -> ActivitySample:
    return ActivitySample(
        track_id=group,
        group=group,
        name=None,
        started_at_utc=None,
        distance_m=km.get("distance_m", 5000.0),
        ascent_m=km.get("ascent_m", 300.0),
        descent_m=km.get("descent_m", 300.0),
        moving_time_s=moving_s,
    )


def method_sample(group: int, factors: dict[str, float]) -> MethodSample:
    """A one-hour activity whose reference time per method is factor x 1 h."""
    return MethodSample(
        sample(group),
        {name: factors.get(name, 1.0) * HOUR for name in SCENARIO_METHODS},
    )


def by_name(result: MethodComparison, name: str) -> MethodError:
    return next(m for m in result.methods if m.method == name)


def test_published_errors_are_observed_ratios() -> None:
    # DIN gives 1.2 h for every 1 h hike: +20 %; Swiss 0.9 h: -10 %.
    samples = [method_sample(g, {"din33466": 1.2, "swiss": 0.9}) for g in range(3)]
    result = compare_methods(samples, BaselineParams(min_groups=5))
    din = by_name(result, "din33466")
    swiss = by_name(result, "swiss")
    assert din.published_median_error == pytest.approx(0.2)
    assert din.published_median_abs_error == pytest.approx(0.2)
    assert swiss.published_median_error == pytest.approx(-0.1)
    assert swiss.published_median_abs_error == pytest.approx(0.1)
    assert [m.method for m in result.methods] == list(SCENARIO_METHODS)


def test_below_the_minimum_nothing_is_validated_or_named() -> None:
    samples = [method_sample(g, {"tobler": 1.5}) for g in range(4)]
    result = compare_methods(samples, BaselineParams(min_groups=5))
    assert result.status is FitStatus.NOT_ENOUGH_DATA
    assert result.n_groups == 4
    assert result.lowest == ()
    assert all(m.multiplier is None and m.validation is None for m in result.methods)


def test_a_method_off_by_a_constant_factor_validates_exactly() -> None:
    # Tobler is 1.25 x the recorded time on every route: a personal factor of
    # 1.25 predicts every held-out route exactly. DIN varies by route
    # (1.0, 1.1, ... 1.4), so its held-out predictions miss.
    samples = [
        method_sample(g, {"tobler": 1.25, "din33466": 1.0 + 0.1 * g}) for g in range(5)
    ]
    result = compare_methods(samples, BaselineParams(min_groups=5))
    assert result.status is FitStatus.FITTED
    tobler = by_name(result, "tobler")
    assert tobler.multiplier == pytest.approx(1.25)
    assert tobler.validation is not None
    assert tobler.validation.median_abs_error == pytest.approx(0.0, abs=1e-12)
    din = by_name(result, "din33466")
    assert din.validation is not None and din.validation.median_abs_error > 0.05
    # The two methods left at 1.0 everywhere validate exactly too: a tie.
    assert set(result.lowest) == {"tobler", "naismith_langmuir", "swiss"}


def test_ties_within_the_tolerance_are_all_named() -> None:
    # DIN fits every route exactly; Tobler alternates between 1.0 and 1.004 x
    # the recorded time, so its held-out errors are below 0.4 %: within a
    # tolerance of 1 point it ties with DIN, without tolerance it does not.
    samples = [
        method_sample(g, {"din33466": 1.0, "tobler": 1.0 + 0.004 * (g % 2)})
        for g in range(5)
    ]
    loose = compare_methods(
        samples, BaselineParams(min_groups=5, method_tie_error=0.01)
    )
    strict = compare_methods(
        samples, BaselineParams(min_groups=5, method_tie_error=0.0)
    )
    assert "tobler" in loose.lowest
    assert "tobler" not in strict.lowest
    assert "din33466" in strict.lowest


def test_din_matches_the_personal_multiplier_fit() -> None:
    # The same activities, the same leave-one-route-out step as ADR-016.
    acts = [
        sample(g, moving_s=HOUR * (1.5 + 0.1 * g), ascent_m=200.0 + 100 * g)
        for g in range(6)
    ]
    samples = [
        MethodSample(
            a,
            method_reference_times(
                ScenarioInputs(
                    a.distance_m, a.ascent_m, a.descent_m, steps=((a.distance_m, 0.0),)
                ),
                DIN_33466_STANDARD,
            ),
        )
        for a in acts
    ]
    fit = fit_speed_multiplier(acts, BaselineParams(min_groups=5))
    din = by_name(compare_methods(samples, BaselineParams(min_groups=5)), "din33466")
    assert fit.validation is not None and din.validation is not None
    assert din.validation == fit.validation
    assert din.multiplier == pytest.approx(fit.multiplier)


def test_reference_times_for_every_method() -> None:
    # 5 km flat: DIN 5000 / 4000 m/h = 1.25 h; Swiss 5000 / 4000 = 1.25 h;
    # Naismith 5000 / 5000 = 1 h; Tobler 5000 / 5036 m/h on the flat.
    times = method_reference_times(
        ScenarioInputs(5000.0, 0.0, 0.0, steps=((5000.0, 0.0),)), DIN_33466_STANDARD
    )
    assert times["din33466"] == pytest.approx(1.25 * HOUR)
    assert times["swiss"] == pytest.approx(1.25 * HOUR)
    assert times["naismith_langmuir"] == pytest.approx(HOUR)
    tobler_flat_m_h = 6000 * math.exp(-3.5 * 0.05)
    assert times["tobler"] == pytest.approx(5000 / tobler_flat_m_h * HOUR)


def test_profile_methods_need_the_profile() -> None:
    with pytest.raises(ScenarioInputError):
        method_reference_times(ScenarioInputs(5000.0, 300.0, 300.0), DIN_33466_STANDARD)
