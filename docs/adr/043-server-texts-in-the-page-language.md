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
-   **Not covered:** the CLI, and texts that only the CLI prints (downloads, backups,
    the basemap, OpenStreetMap). The coverage test reaches what generated
    hikes produce; DEM-based and weather texts are covered by the source
    scan, not by a run.
-   **Matching costs little:** about 270 patterns (the page's own keys
    with placeholders included), compiled once per language, and each text
    is matched once (cached).

## Addendum: the explanations (Phase 18.2)

The explanation templates of `alpha.explain` are `msg()` templates too, but
their texts are not matched against the dictionary: an explanation sentence
is built from several templates (a sentence, a list of parts, fixed words
such as the kind of way), and matching the finished sentence would be
ambiguous.

-   **Decision:** `msg()` returns a `str` that keeps its template and values
    (`Text`; `listed()` keeps a list's parts). The explanation report gives
    each statement this tree as `template` (report format 43). The German
    page fills the German templates from the tree; a number gets the
    decimal comma, any other value is a server text itself. The English
    `text` is unchanged and stays what the validator and the model see.
-   **The German text is checked like a model's German answer:**
    `tests/integration/test_explain_german.py` renders every statement of
    generated hikes' explanations (track, scenarios with standard and
    personal speeds, baseline, comparison) in German, as the page does
    (mirror in `tests/server_texts.py`), and hands it to `explain()` as the
    answer of a rewriter with `language="German"`: each must be accepted.
    `scripts/eval_explain.py --templates` does the same on your reports.
-   **Attacks:** eight attacks start from the German draft (doubled moving
    time, a lost decimal comma, ascent and descent swapped, one stop more,
    "immer", rain and fog, a thunderstorm and turning back, beginners).
    The German word list gained the English list's remaining conditions,
    advice, and certainty words (Regen, Schnee, Nebel, Gewitter, Umkehren,
    geeignet, Anfänger, immer, …); without them three of the attacks were
    accepted.
-   **Measured** on 62 explanation reports of the personal reference
    data: 62/62 English and 62/62 German templates pass every check; 0 of
    1,115 attacks accepted. The swap attack is skipped where ascent and
    descent are equal (a loop), where the swap is the correct text.
-   **Alternatives:** a second set of German templates in Python (two
    copies of every sentence to keep in step, and the page dictionary
    would no longer be the one place for German); asking the local model
    for German (opt-in, slow, and not always available).
-   **Still English:** the CLI's explanations.
