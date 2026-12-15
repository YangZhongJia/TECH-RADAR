from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api import admin as admin_api
from app.api import admin_growth as admin_growth_api
from app.api import admin_testing as admin_testing_api
from app.api import analytics as analytics_api
from app.api import public as public_api
from app.api import seo as seo_api
from app.api import subscriptions as subscriptions_api
from app.api import testing as testing_api
from app.core.config import settings
from app.core.errors import install_error_handlers
from app.core.logging import configure_logging
from app.core.ratelimit import RateLimitMiddleware

logger = logging.getLogger("techradar")


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    logger.info("api starting", extra={"app_env": settings.app_env})
    yield
    logger.info("api stopping")


app = FastAPI(
    title="TECH RADAR API",
    version="0.3.2",
    docs_url="/api/docs" if settings.app_env != "production" else None,
    openapi_url="/api/openapi.json" if settings.app_env != "production" else None,
    lifespan=lifespan,
)

# Host allow-list is opt-in via TRUSTED_HOSTS so local dev and IP-only deploys
# keep working; set it once a domain points at the server.
if settings.trusted_hosts.strip():
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=[host.strip() for host in settings.trusted_hosts.split(",") if host.strip()],
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    # X-Subscription-Token carries the newsletter token on GETs; without it the
    # browser blocks the preflight and the confirm page cannot read its state.
    allow_headers=["Content-Type", "X-CSRF-Token", "X-Request-ID", "X-Subscription-Token"],
)
app.add_middleware(RateLimitMiddleware)
install_error_handlers(app)


@app.middleware("http")
async def strip_nul_bytes(request: Request, call_next):
    """Drop NUL bytes from the query string and path before anything hits the database.

    PostgreSQL text cannot hold 0x00, and searched endpoints pass `q` straight
    into ILIKE while detail routes pass the slug into an equality test, so both
    `?q=%00` and `/api/v1/projects/%00` used to answer 500. Removing the byte
    keeps the request usable instead of crashing the page.
    """
    raw = request.scope.get("query_string", b"")
    if b"\x00" in raw or b"%00" in raw:
        request.scope["query_string"] = raw.replace(b"\x00", b"").replace(b"%00", b"")
    path = request.scope.get("path", "")
    if "\x00" in path:
        cleaned = path.replace("\x00", "")
        request.scope["path"] = cleaned
        request.scope["raw_path"] = cleaned.encode("utf-8")
    return await call_next(request)


@app.middleware("http")
async def select_content_language(request: Request, call_next):
    """Pick the copy language for this request.

    `?lang=en` wins; otherwise the browser's Accept-Language decides. The value
    lives in a context variable so serializers do not thread it through every
    function signature.
    """
    from app.services.content_language import set_language

    requested = request.query_params.get("lang")
    if requested is None:
        header = request.headers.get("accept-language", "")
        # "en-US,en;q=0.9,zh;q=0.8" -- the first tag decides.
        requested = header.split(",")[0].split(";")[0] if header else None
    set_language(requested)
    return await call_next(request)


@app.middleware("http")
async def disable_api_caching(request: Request, call_next):
    """Responses carry no validator, so a browser may serve a stale JSON body
    from its heuristic cache long after collection has moved on. The data is
    live, so forbid caching outright."""
    response = await call_next(request)
    if request.url.path.startswith(settings.api_prefix):
        response.headers["Cache-Control"] = "no-store"
    return response

app.include_router(public_api.router, prefix=settings.api_prefix, tags=["public"])
if settings.feature_testing_channel:
    app.include_router(testing_api.router, prefix=f"{settings.api_prefix}/testing", tags=["testing"])
app.include_router(admin_api.router, prefix=f"{settings.api_prefix}/admin", tags=["admin"])
if settings.feature_testing_channel:
    app.include_router(admin_testing_api.router, prefix=f"{settings.api_prefix}/admin/testing", tags=["admin-testing"])
    app.include_router(subscriptions_api.router, prefix=f"{settings.api_prefix}/subscriptions", tags=["subscriptions"])
app.include_router(analytics_api.router, prefix=settings.api_prefix, tags=["analytics"])
app.include_router(admin_growth_api.router, prefix=f"{settings.api_prefix}/admin", tags=["admin-growth"])
# Crawlers expect the sitemap at the root, so this one carries no prefix.
app.include_router(seo_api.router, tags=["seo"])


@app.get("/health", tags=["system"])
def health() -> dict:
    return {"status": "ok", "service": settings.app_name, "version": "0.3.2"}


@app.get(f"{settings.api_prefix}/health", tags=["system"])
def health_v1() -> dict:
    return {"status": "ok", "service": settings.app_name, "version": "0.3.2"}
