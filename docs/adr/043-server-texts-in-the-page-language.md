# ADR-043: ALPHA's own texts in the page language, recognised by their template

**Status:** Accepted
**Date:** 2026-12-12
**Code:** `alpha.domain.text` (`msg`), `api/static/js/notes.js`
(`serverText`), `api/static/js/api.js`, `tests/server_texts.py`,
`tests/integration/test_server_texts.py`

## Context

The page has been bilingual since Phase 11 (ADR-020 for the explanations;
`t()` for the page's own texts). ALPHA's own texts are a different case: the
server writes the quality warnings, the notes of the reports, the reasons
an activity was left out, the `alpha check` findings, and the API's error
messages, all in English. The page translated fixed notes when they were
dictionary keys, and about 25 texts with values through hand-written
regular expressions in `notes.js`. Every UX review since Phase 11 found
English on the German page: each new note with a number needed a new
pattern, and nothing checked that one existed.

Three ways were considered:

1.  **Codes and values in the reports.** Every text field gets a code and
    its parameters next to it (`{"message": ..., "code": ..., "params":
    ...}`), and the page translates by code. Clean for a new API, but it
    changes about 30 report fields and their schemas (`extra="forbid"`),
    the golden files, the CSV export, and the CLI output, and every text
    needs a code name besides its wording.
2.  **The server writes German.** The API takes the page language and the
    report builders write German texts. It needs a German dictionary in
    Python besides the page's, a language parameter through every report
    function, and reports that differ by language, which the goldens and
    the CLI would have to follow.
3.  **The page recognises the text by its template.** The server builds
    each text from a template with named placeholders; the template, as
    written, is the key of the page's dictionary. The page finds the
    template that matches the English text, takes the values out, and
    fills the German template with them.

## Decision

Option 3.

-   **`msg(template, **params)`** in `alpha.domain.text` (standard library
    only) returns the English text: the template with `{name}`
    placeholders filled. It is used wherever a text for people can reach
    the page: quality warnings, report notes and reasons, check findings,
    file read errors, and the errors the API maps (`TRACK_NOT_FOUND`,
    `INVALID_EDIT`, `DEM_PROFILE_MISSING`, …). Fixed texts go through
    `msg()` too, so the test sees them.
-   **Rules for a template**, checked by reading the source
    (`tests/server_texts.py`, with Python's own parser):
    -   the template is a string literal;
    -   placeholders are plain `{name}`, without a format spec: the caller
        rounds and formats a number (`f"{x:.1f}"`) and passes the result;
    -   every placeholder has exactly one keyword argument;
    -   `js/i18n-de.js` has the template as a key, with the same
        placeholders (and the page test no longer counts it as stale).
-   **The page** (`serverText` in `js/notes.js`, also called `noteText`):
    -   a text that is a key is translated as before;
    -   otherwise the keys with placeholders are tried as patterns, the one
        with the most literal text first; the first match wins;
    -   a value that looks like a number is shown in the page's number
        format (`0.8` → `0,8`), except placeholders named `id` or ending
        in `_id`; any other value is translated when it is a key itself
        (`activity` → `Aktivität`);
    -   no match: the English text stays.
-   **Errors:** `api.js` translates the message of every error response,
    so every view that shows `e.message` shows it in the page language;
    the English message stays on the error (`e.english`) for the page's
    own checks.
-   **Unchanged:** the report JSON, its schemas, the golden files, the
    export, and the CLI, which stays English. Two texts changed their
    English wording to fit a template: the note on comparing two kinds of
    track ("Comparing a track of kind planned with one of kind activity"),
    and the two file errors that pass on the XML parser's message ("The file
    is not readable XML: …").

## Evidence

-   **The source scan** found 130 `msg()` calls with 115 different
    templates in 35 modules; each template has its German entry with the
    same placeholders.
-   **No template hides another:** filled with sample values, every
    template is recognised as itself (or as one that differs only in its
    placeholder names).
-   **The reports and errors:** on six generated hikes and a planned route
    (one trip, recorded elevation, standard and personal speeds), the test
    collects every text from the track, pacing, same-line, climb,
    scenario, suggestion, check, baseline, progress, comparison,
    alternatives, and trip reports, plus ten error responses the page can
    meet. Every one is translatable. The first run found 8 that were not
    (fixed notes and error messages); they are templates now.
-   **On the page** (headless Edge, German, demo data): the check findings,
    the "kind guessed" warning, the scenario notes, and the Progress
    reasons are German.

## Consequences

-   **A new text for people is `msg("...")`**, and its German entry goes
    in the same change; the tests fail otherwise.
-   **Values from outside stay English:** a library's or a service's own
    message (the XML parser's, an HTTP error's detail) is passed as a
    value and shown as it came.
-   **Not covered:** the explanations (templates of `alpha.explain`, Phase
    18.2), the CLI, and texts that only the CLI prints (downloads, backups,
    the basemap, OpenStreetMap). The coverage test reaches what generated
    hikes produce; DEM-based and weather texts are covered by the source
    scan, not by a run.
-   **Matching costs little:** about 270 patterns (the page's own keys
    with placeholders included), compiled once per language, and each text
    is matched once (cached).
