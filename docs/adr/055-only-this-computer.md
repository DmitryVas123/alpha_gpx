# ADR-055: Only this computer: Host and Origin checks on the local API

-   Status: Accepted
-   Date: 2026-12-28
-   Phase: 24.7 (UX session fixes)

## Context

`alpha serve` listens on 127.0.0.1 and has no authentication (ADR-011):
the data is personal, and only programs on this computer can reach the
port. The UX session of 2026-12-27 showed that a web page can still reach
it through the browser:

-   **DNS rebinding.** A site points its own name at 127.0.0.1 after the
    page has loaded. The browser then treats requests to the local port
    as same-origin with that site, so its script can read `GET /tracks`
    and the geometry routes, which carry coordinates (ADR-022). The
    server answered a request with `Host: evil.example` with 200.
-   **Cross-site writes.** A form or `fetch` from another site may send a
    simple POST (`text/plain`) without asking first. `POST /files`
    parsed it and imported the file.

## Decision

-   **Host:** a request must name this computer: `127.0.0.1`, `localhost`,
    `::1`, or the address `alpha serve --host` was started on. Any other
    name is refused with 400 `HOST_NOT_ALLOWED`. A rebinding page sends
    its own name, so it gets nothing.
-   **Origin:** a request that changes data (anything but GET, HEAD, and
    OPTIONS) and carries an `Origin` header is refused with 403
    `ORIGIN_NOT_ALLOWED` unless the origin's host is the request's own
    host. The page's own requests are same-origin; scripts and `curl`
    send no `Origin` and are unaffected.
-   **Every interface:** with `--host 0.0.0.0` (or `::`) the names the
    server is reached by are not known in advance, so the host check is
    off. `alpha serve` already warns that the API is then open to the
    network without authentication. The Origin check stays on.
-   One middleware in `alpha.api.app`; the messages are `msg()` templates
    with German entries (ADR-043).

## Not chosen

-   **A token** printed by `alpha serve` and required on every request:
    it would stop both attacks and more, but the page would need it in
    every request, and a bookmark or a second tab would stop working. It
    stays an idea for serving beyond this computer (backlog).
-   **CORS headers:** CORS decides what a browser lets a page *read*; it
    does not stop a simple POST from being sent, and without the Host
    check a rebinding page is same-origin anyway.
-   **Checking `Sec-Fetch-Site`:** not sent by every client; `Origin` is
    sent on every cross-site write by current browsers.

## Consequences

-   A page or tool that addresses the server by another name (a name in
    `hosts`, a reverse proxy) is refused unless the server was started
    with that host.
-   Tests address the app as `http://127.0.0.1`
    (`TestClient(..., base_url=...)`); `tests/integration/test_api.py`
    has the refused and the allowed cases.
-   DATA_MODEL.md §6.1 (format 56) lists the two error codes.
