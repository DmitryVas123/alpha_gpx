"""HTTP API (ARCHITECTURE.md §7, ADR-011).

``create_app`` wires the shared context, error handlers, request log, and
the routers. Route handlers live in ``alpha.api.routers`` and only translate
HTTP to use cases; JSON is built by ``alpha.report`` and validated against
``alpha.api.schemas``.
"""

import mimetypes
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from alpha import __version__
from alpha.api.context import ApiContext
from alpha.api.errors import install_error_handlers
from alpha.api.request_log import install_request_log
from alpha.api.routers import ROUTERS
from alpha.api.routers.meta import STATIC
from alpha.application.profiles import DEFAULT_PROFILE
from alpha.domain.text import msg
from alpha.llm import DEFAULT_MODEL

# Names of this computer a request may use, besides the address served on.
LOOPBACK_NAMES = frozenset({"127.0.0.1", "localhost", "::1"})
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def _host_name(netloc: str) -> str:
    """The host of a ``Host`` header or an origin's netloc, without the port
    and the brackets of an IPv6 address, in lower case."""
    netloc = netloc.strip().lower()
    if netloc.startswith("["):
        return netloc[1 : netloc.find("]")] if "]" in netloc else netloc
    return netloc.rsplit(":", 1)[0] if netloc.count(":") == 1 else netloc


def _refused(status: int, code: str, message: str) -> Response:
    return JSONResponse(
        {"error": {"code": code, "message": message}}, status_code=status
    )


def create_app(
    data_dir: Path,
    dem_api_key: str | None = None,
    llm_model: str = DEFAULT_MODEL,
    profile: str = DEFAULT_PROFILE,
    host: str = "127.0.0.1",
) -> FastAPI:
    """``data_dir`` is the base data directory and ``profile`` the profile
    active at start (ADR-021). ``dem_api_key`` enables DEM downloads
    (``POST /tracks/{id}/dem``) and ``llm_model`` names the local Ollama
    model. Both are passed in by the entry point; the key is kept in memory
    and never returned or logged. ``host`` is the address served on: besides
    the loopback names, the only name a request may address (ADR-055)."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        context = ApiContext.open(data_dir, profile, llm_model, dem_api_key)
        app.state.context = context
        try:
            yield
        finally:
            context.workspace.close()

    app = FastAPI(
        title="ALPHA",
        version=__version__,
        description=(
            "Deterministic analysis of GPX planned routes and recorded activities. "
            "Values are labelled calculated, estimated, observed, or unknown. "
            "ALPHA is not a navigation system and never says a route is safe."
        ),
        lifespan=lifespan,
    )
    install_error_handlers(app)
    install_request_log(app)
    served = host.lower().strip("[]")
    # On every interface (0.0.0.0, ::) the names it is reached by are not
    # known: ``alpha serve`` warns that the API is then open to the network.
    any_name = served in ("0.0.0.0", "::")
    allowed = LOOPBACK_NAMES | {served}

    # A page on another site can make the browser send requests here, by
    # pointing its own domain name at 127.0.0.1 (DNS rebinding) or by posting
    # a form. Only requests that name this computer are answered, and changes
    # come only from this page (ADR-055).
    @app.middleware("http")
    async def only_this_computer(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        name = _host_name(request.headers.get("host", ""))
        if not any_name and name not in allowed:
            return _refused(
                400, "HOST_NOT_ALLOWED", msg("requests must address this computer")
            )
        origin = request.headers.get("origin")
        if (
            request.method not in SAFE_METHODS
            and origin is not None
            and _host_name(origin.split("://", 1)[-1].split("/", 1)[0]) != name
        ):
            return _refused(
                403, "ORIGIN_NOT_ALLOWED", msg("changes come only from this page")
            )
        return await call_next(request)

    # The page's own files change with ALPHA's code: the browser asks again
    # each time (cheap on this computer) instead of running stale modules
    # after an update. The pinned vendor files keep normal caching.
    @app.middleware("http")
    async def revalidate_page_files(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        path = request.url.path
        if path == "/" or (
            path.startswith("/static/") and not path.startswith("/static/vendor/")
        ):
            response.headers["Cache-Control"] = "no-cache"
        return response

    for router in ROUTERS:
        app.include_router(router)
    # The page's own files and the vendored map libraries (ADR-022). Module
    # scripts need a JavaScript type, which Windows may not know for .mjs.
    mimetypes.add_type("text/javascript", ".mjs")
    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
