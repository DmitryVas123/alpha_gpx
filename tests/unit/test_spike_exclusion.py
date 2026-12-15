"""Elevation spikes and steep bins (ADR-047): the fit leaves spiked
activities out, and Tobler refuses bins steeper than 100 %."""

import pytest

from alpha.domain.analysis import TrackSummary
from alpha.domain.quality import QualityWarning, WarningCode
from alpha.domain.scenarios import (
    DIN_33466_STANDARD,
    TOBLER_MAX_GRADIENT,
    ScenarioInputError,
    ScenarioInputs,
    tobler_breakdown,
)
from alpha.modelling import ActivitySample, BaselineParams
from alpha.modelling.baseline import sample_from_summary

SUMMARY = TrackSummary(
    distance_m=10_000.0,
    distance_raw_m=10_000.0,
    distance_3d_m=None,
    ascent_m=500.0,
    descent_m=500.0,
    min_elevation_m=500.0,
    max_elevation_m=1000.0,
    elapsed_time_s=4 * 3600.0,
    moving_time_s=3.5 * 3600.0,
    stopped_time_s=0.5 * 3600.0,
    recording_gap_s=0.0,
    stop_count=2,
    distance_while_stopped_m=0.0,
)
SPIKE = QualityWarning(WarningCode.ELEVATION_SPIKE_DETECTED, "spike", (10, 11), 2)
JUMP = QualityWarning(WarningCode.GPS_JUMP_DETECTED, "jump", (5,), 1)


def sample(**kw: object) -> ActivitySample | str:
    return sample_from_summary(SUMMARY, track_id=1, group=1, **kw)  # type: ignore[arg-type]


def test_a_spiked_activity_is_left_out_with_the_reason() -> None:
    reason = sample(warnings=(SPIKE,))
    assert isinstance(reason, str)
    assert reason == "elevation spikes (2 step(s)) in the elevation used"


def test_other_warnings_keep_the_activity() -> None:
    assert isinstance(sample(warnings=(JUMP,)), ActivitySample)
    assert isinstance(sample(), ActivitySample)  # no warnings given


def test_the_excluded_codes_are_a_parameter() -> None:
    keep = BaselineParams(exclude_warnings=())
    assert isinstance(sample(warnings=(SPIKE,), params=keep), ActivitySample)
    jumps = BaselineParams(exclude_warnings=("GPS_JUMP_DETECTED",))
    assert sample(warnings=(JUMP,), params=jumps) == (
        "analysis warning GPS_JUMP_DETECTED"
    )


def inputs(*steps: tuple[float, float]) -> ScenarioInputs:
    distance = sum(length for length, _ in steps)
    ascent = sum(change for _, change in steps if change > 0)
    descent = -sum(change for _, change in steps if change < 0)
    return ScenarioInputs(distance, ascent, descent, steps=steps)


@pytest.mark.parametrize("change", [60.0, -60.0])  # 120 % up or down
def test_tobler_refuses_a_bin_steeper_than_100_percent(change: float) -> None:
    with pytest.raises(ScenarioInputError, match=r"steeper than 100 % \(1 here\)"):
        tobler_breakdown(inputs((50.0, 0.0), (50.0, change)), DIN_33466_STANDARD)


def test_tobler_still_runs_up_to_100_percent() -> None:
    # 50 m at exactly 100 %: W = 6000 exp(-3.5 * 1.05) m/h, by hand.
    result = tobler_breakdown(inputs((50.0, 50.0)), DIN_33466_STANDARD)
    speed_m_h = 6000 * 2.718281828459045 ** (-3.5 * 1.05)
    assert result.moving_s == pytest.approx(50 / speed_m_h * 3600)
    assert TOBLER_MAX_GRADIENT == 1.0
