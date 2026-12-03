from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api import admin as admin_api
from app.api import public as public_api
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
    version="0.2.0",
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
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token", "X-Request-ID"],
)
app.add_middleware(RateLimitMiddleware)
install_error_handlers(app)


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
app.include_router(admin_api.router, prefix=f"{settings.api_prefix}/admin", tags=["admin"])


@app.get("/health", tags=["system"])
def health() -> dict:
    return {"status": "ok", "service": settings.app_name, "version": "0.2.0"}


@app.get(f"{settings.api_prefix}/health", tags=["system"])
def health_v1() -> dict:
    return {"status": "ok", "service": settings.app_name, "version": "0.2.0"}
