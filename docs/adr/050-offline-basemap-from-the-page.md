# ADR-050: The offline basemap from the page

-   Status: Accepted
-   Date: 2026-12-16
-   Phase: 21.5

## Context

The map of all hikes (ADR-049) and every track map draw on an offline
basemap that `alpha get-map --yes` cuts from a Protomaps build
(ADR-023). Without it the lines lie on a plain background. In the UX
session of Phase 21.4 a first-time user read "offline map" in the
intro and saw a plain background; the only way to the file was a
terminal command in a note under the map. The page already downloads
with the user's consent in two places: terrain-model tiles (ADR-012)
and the weather of an activity (ADR-029), each after a confirmation
that says what is sent.

The owner chose a page button (2026-12-16) over leaving the download
to the terminal.

## Decision

-   **Two routes:**
    -   `GET /map/basemap/plan` (no network): what a download would
        cover, as counts only: tracks in all profiles, areas after
        snapping and joining, margin, most detailed zoom, an upper bound
        on tiles, the size limit, and the two hosts. The areas are
        coordinates and are never returned.
    -   `POST /map/basemap`: what `alpha get-map --yes` does, with the
        same defaults (3 km around each track, zoom up to 15, at most
        500 MB; `alpha.application.basemap` holds them for both). It
        reads the build list and the build's index, refuses a map above
        the limit (`downloaded: false`, nothing written), and otherwise
        writes the file. The response has the build, the number of tiles
        and requests, and the size; no coordinates.
-   **Only after a confirmation on the page.** A "Download the offline
    map…" button next to the basemap note of the Map view first asks
    the plan, then a `confirm()` names the number of areas and tracks
    (of all profiles: the file is shared, ADR-023), the hosts, what they
    learn (which tiles are read: areas of about 10 × 7 km, never the
    tracks), and the limit. Nothing is contacted before the OK. After a
    download the page draws the map again on the new file.
-   **One download at a time:** a second request while one runs gets
    409 `BASEMAP_BUSY`; no tracks gives 409 `NO_TRACKS`; a failing
    server gives 502 `BASEMAP_DOWNLOAD_FAILED` with a text the page
    translates (the basemap adapter's messages are `msg()` templates
    since this step, ADR-043).
-   **Synchronous:** the request lasts as long as the download; the
    page says it can take some minutes and disables the button. The
    file is written through a temporary file (ADR-023), so a cancelled
    or failed download leaves the old map in place.
-   **The network rule** in CLAUDE.md §4 names `POST /map/basemap` after
    a confirmation on the page beside `alpha get-map --yes`. Tests patch
    the Protomaps functions; none uses the network.

## Alternatives

-   **Terminal only (as before):** no new network path, but the page
    promises an offline map it cannot get, and most users of the page
    never read the note under it.
-   **A background job with progress:** a progress bar for large maps,
    but a job table, polling, and cancellation for one download that
    usually takes seconds (about 14 MB for tracks in two areas).
    Revisit if large maps turn out to be common.
-   **Asking twice (size first, then download):** the exact size is
    known only after reading the remote index, which already contacts
    the server. One confirmation with the limit, as `--yes` does,
    contacts nothing before the OK.
-   **Downloading only around the active profile's tracks:** the file is
    shared by all profiles (ADR-023); a map per profile would need a
    second file and a choice on every page.

## Consequences

-   A new network path from the page; the confirmation states its hosts
    and what they learn, and `tests/integration/test_basemap.py` checks
    that neither the plan nor the download response, nor the log,
    contains the test track's coordinates.
-   The privacy test of ADR-049 requests the plan route like every GET
    route; the POST is checked in `test_basemap.py` with a fake build.
-   The plan and the download are reports with `format_version` (50).
