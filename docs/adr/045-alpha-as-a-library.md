# ADR-045: ALPHA as a library for other projects

-   Status: Accepted
-   Date: 2026-12-12
-   Phase: 19.1

## Context

The owner has no new recorded activities, so the next evidence for
ALPHA's methods and thresholds comes from public hike collections,
synthetic hikes, and benchmarks. That work lives in a separate
repository (the dataset project, Project_Backlog.md): other people's
hikes must never enter ALPHA's repository, its database, or the owner's
personal fit (the same rule as for synthetic data, ADR-021).

The dataset project needs ALPHA's reading, analysis, duration methods,
and fitting, applied to thousands of files without a database. All of
these are already pure functions, but spread over many modules whose
names and arguments change between phases. Calling them directly would
break the other project at every refactoring, without anyone noticing.

## Decision

-   **One module, `alpha.library`,** re-exports the functions and types
    another project may use; its `__all__` is the interface:
    -   reading: `read_file(data, file_name)` (GPX or FIT bytes, told
        apart by the FIT header; ALPHA's import uses the same function);
    -   analysis: `analyse`, `AnalysisParams`, `Analysis`, `TrackSummary`,
        `Track`, `ALGORITHM_VERSION`;
    -   duration methods: `SCENARIO_METHODS`, `run_scenarios`,
        `din_assumptions`;
    -   fitting: `sample_from_summary` (an activity's sample, or the reason
        it cannot be one), `fit_speed_multiplier` and `fit_split_speeds`
        (both validated by route, ADR-016/017), `BaselineParams`;
    -   routes: `route_groups` (the same line by shape, ADR-032), so a
        collection's hikes can be grouped by route without a plan link.
    -   method comparison (added in 19.3, ADR-046): `method_inputs`,
        `ScenarioInputs`, `method_reference_times`, `MethodSample`,
        `compare_methods`, `MethodComparison`.
-   **Only reading, domain, and modelling:** the module imports
    `alpha.domain`, `alpha.gpx`, `alpha.fit`, and `alpha.modelling`; no
    storage, network, or entry points. Inside ALPHA only the application
    layer and the entry points may import it (`tests/test_architecture.py`).
-   **Pinned:** `tests/integration/test_library.py` pins the names and
    each function's parameters, and runs the whole chain on generated
    hikes with a known pace. A change to the interface is a change for
    other projects and is noted in the CHANGELOG.
-   **No new behaviour:** the checks that turn an analysis into a fit
    sample moved from the application layer to
    `alpha.modelling.sample_from_summary`, unchanged, so ALPHA and the
    dataset project apply the same gates.

## Consequences

-   The dataset project pins an ALPHA release (Phase 19.5) and calls
    `alpha.library` only. ALPHA's internal modules stay free to change.
-   The interface is deliberately small. A function the dataset project
    needs later is added here on purpose, with its test, not reached
    from an internal module.
-   Reports (`alpha.report`) are not part of it: their JSON format has
    its own version (`format_version`) and is read through the CLI or
    the API.

## Alternatives

-   **Call internal modules directly:** no work now, but silent breakage
    later.
-   **Use the CLI's JSON output:** stable already, but one process per
    file is slow for thousands of hikes, and the CLI needs a database.
-   **A separate installable package (`alpha-core`):** a cleaner cut, but
    two packages to version and release for one user; not justified
    before the dataset project shows what it needs.
