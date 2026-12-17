"""Which published duration method fits the recorded hikes (Phase 19.3, ADR-046).

For each method in ``SCENARIO_METHODS``, every activity's moving time at the
method's published speeds is compared with the recorded one:

-   *as published*: the method's time against the recorded time, without any
    personal factor (observed against calculated);
-   *with a personal factor*: one speed multiplier fitted on the method, the
    same way as on DIN 33466 (ADR-016), and validated by leaving one route
    group out at a time.

The comparison describes the recorded hikes only. Below ``min_groups``
routes nothing is validated and no method is named as the lowest; within
``method_tie_error`` of the lowest validated error, methods count as equally
low.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np

from alpha.domain.scenarios import SCENARIO_METHODS, DinAssumptions, ScenarioInputs
from alpha.modelling.baseline import (
    ActivitySample,
    BaselineParams,
    FitStatus,
    Validation,
    loro_predictions,
)


def method_reference_times(
    inputs: ScenarioInputs, reference: DinAssumptions
) -> dict[str, float]:
    """Each method's moving time at its published speeds (multiplier 1). DIN
    33466 uses ``reference``; the other methods have fixed speeds of their own.
    Raises ``ScenarioInputError`` when a method cannot run on the inputs (a
    profile method without the profile)."""
    return {
        name: m.breakdown(inputs, reference, 1.0).moving_s
        for name, m in SCENARIO_METHODS.items()
    }


@dataclass(frozen=True)
class MethodSample:
    """An activity's sample with each method's moving time at its published
    speeds (``method_reference_times``), the input of ``compare_methods``."""

    sample: ActivitySample
    reference_moving_s: Mapping[str, float]  # by method, at published speeds


@dataclass(frozen=True)
class MethodError:
    method: str
    label: str
    # Observed against calculated: method / recorded moving time - 1, median
    # over activities (positive: the method gives more time than you took).
    published_median_error: float
    published_median_abs_error: float
    # One personal factor on this method (geometric mean over route groups)
    # and its leave-one-route-out errors; None below the minimum of routes.
    multiplier: float | None = None
    validation: Validation | None = None


@dataclass(frozen=True)
class MethodComparison:
    """How far each duration method is from the recorded moving times: the
    error at published speeds and, from ``min_groups`` routes on, after a
    personal multiplier validated by leaving one route out at a time."""

    status: FitStatus
    n_activities: int
    n_groups: int
    min_groups: int
    methods: tuple[MethodError, ...]  # registry order
    # Methods with the lowest validated error (ties within method_tie_error);
    # empty below the minimum of routes.
    lowest: tuple[str, ...] = ()


def _errors(values: Sequence[float]) -> tuple[float, float]:
    arr = np.array(values)
    return float(np.median(arr)), float(np.median(np.abs(arr)))


def compare_methods(
    samples: Sequence[MethodSample], params: BaselineParams | None = None
) -> MethodComparison:
    """Compare every published duration method on the same activities.

    Each sample's ``group`` is its route. Below ``params.min_groups`` routes
    only the errors at published speeds are given; the status says so.
    """
    p = params or BaselineParams()
    acts = [x.sample for x in samples]
    n_groups = len({s.group for s in acts})
    fitted = n_groups >= p.min_groups
    methods: list[MethodError] = []
    for name, spec in SCENARIO_METHODS.items():
        if not acts:
            break
        ref = [x.reference_moving_s[name] for x in samples]
        median, median_abs = _errors(
            [r / s.moving_time_s - 1 for r, s in zip(ref, acts, strict=True)]
        )
        multiplier: float | None = None
        validation: Validation | None = None
        if fitted:
            by_group: dict[int, list[float]] = {}
            for r, s in zip(ref, acts, strict=True):
                by_group.setdefault(s.group, []).append(math.log(r / s.moving_time_s))
            multiplier = math.exp(
                float(np.mean([np.mean(v) for v in by_group.values()]))
            )
            predicted = loro_predictions(acts, ref)
            errors = np.abs(
                [q / s.moving_time_s - 1 for q, s in zip(predicted, acts, strict=True)]
            )
            validation = Validation(
                folds=n_groups,
                median_abs_error=float(np.median(errors)),
                max_abs_error=float(errors.max()),
            )
        methods.append(
            MethodError(
                name,
                spec.label,
                median,
                median_abs,
                multiplier,
                validation,
            )
        )
    lowest: tuple[str, ...] = ()
    if fitted and methods:
        best = min(m.validation.median_abs_error for m in methods if m.validation)
        lowest = tuple(
            m.method
            for m in methods
            if m.validation
            and m.validation.median_abs_error <= best + p.method_tie_error
        )
    return MethodComparison(
        status=FitStatus.FITTED if fitted else FitStatus.NOT_ENOUGH_DATA,
        n_activities=len(acts),
        n_groups=n_groups,
        min_groups=p.min_groups,
        methods=tuple(methods),
        lowest=lowest,
    )
