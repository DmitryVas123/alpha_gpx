# ADR-052: Facts for language models on the documentation site

-   Status: Accepted
-   Date: 2026-12-17
-   Phase: 22.4

## Context

People increasingly find and use a library through a language model:
a search assistant answering "which Python tool estimates hiking time",
or a coding assistant writing code against `alpha.library`. Such a model
reads HTML pages poorly (navigation, scripts, a search index) and has a
limited context. The owner asked (2026-12-16) for the project to be easy
to find and use this way: `llms.txt` on the site, clear facts for AI
search, and help for coding assistants.

The [llms.txt proposal](https://llmstxt.org/) is a Markdown file at the
site root: the project's name, a one-paragraph summary, then sections of
links to Markdown versions of the pages, with an "Optional" section a
reader may skip.

## Decision

-   **`llms.txt`** at the site root, written by
    `scripts/build_site_docs.py`:
    -   the summary is the README's first paragraph (one source);
    -   then what ALPHA is not (CLAUDE.md §1), the units and the meaning of
        `None`, and the install lines;
    -   "Docs" (overview, library guide and reference, data model, vision,
        architecture, changelog), "Decisions" (every ADR with its line from
        the index), and "Optional" (roadmap, phase history, backlog, the
        rules for coding assistants).
-   **`llms-full.txt`:** the README, the library guide, the library
    reference, and the glossary of the data model in one file (about
    64 kB), with every relative link made absolute.
-   **A Markdown copy of every page** beside its HTML (`library.md`
    beside `library/`), copied by an MkDocs hook
    (`scripts/mkdocs_hooks.py`) after the build: MkDocs renders every
    `.md` in its source folder as a page, so the copies cannot be put
    there. The links in `llms.txt` point to these copies.
-   **The README opens** with what ALPHA is, for whom (hikers; developers
    and researchers), and what it is not.
-   **Tests** (`tests/integration/test_llms.py`) build both files and the
    copies into a temporary folder without MkDocs and check the format,
    that every link reaches a published file, and that no e-mail address,
    coordinate pair, or name of the owner's own files (from
    `data/local/`) appears in any of them.

## Alternatives

-   **An MkDocs plugin for llms.txt:** a new dependency for two small
    files; the site's page list and link rewriting already live in
    `build_site_docs.py`.
-   **Links to the HTML pages:** works, but a model then reads navigation
    and scripts with every page.
-   **The whole documentation in `llms-full.txt`:** about 600 kB with
    the data model, the phase history, and every ADR (2026-12-17), nine
    times the chosen file and more than most models read at once. The
    decision records stay one link away.
-   **Writing the Markdown copies after `mkdocs build` in the workflow:**
    a second command to remember locally; the hook runs with every
    build.

## Consequences

-   A new page or ADR appears in `llms.txt` without a change here: ADRs
    from the folder, pages from `LLMS_DOCS` and `LLMS_OPTIONAL`.
-   The README's first paragraph is now also the project's summary for
    language models; keep it a plain statement of what ALPHA does.
-   GitHub topics and the repository description are set by the owner on
    GitHub; the roadmap's open items list suggestions.
