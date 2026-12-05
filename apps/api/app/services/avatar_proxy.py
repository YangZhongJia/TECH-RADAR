"""Avatar proxy: fetch a source's own image once, then serve it from our domain.

The site shows each project's real avatar — GitHub serves it at
github.com/{owner}.png and Hugging Face at cdn-avatars.huggingface.co. Both are
outside mainland China, and a visitor there sees a timed-out image, which the
UI degrades to two grey letters. Proxying through the API fixes that without
inventing a logo: the bytes are still the source's own.

Caching is deliberate. An avatar changes rarely, so the first request stores the
bytes on disk and later ones never leave the server. A cache miss that fails
upstream returns 404 rather than an error page, so the browser falls back to
initials exactly as it did before.
"""

from __future__ import annotations

import hashlib
import logging
import re
from pathlib import Path
from urllib.parse import quote, urlsplit

import httpx

logger = logging.getLogger("techradar.avatars")

# Where the bytes live. Mounted as a volume so a redeploy does not re-fetch
# every avatar; losing it only costs one round trip per image.
# A named volume, not /tmp: the proxy serves from the api container while the
# warm task fills the cache from the worker, and /tmp is per container and is
# wiped on every redeploy. Sharing it means one fetch serves every visitor and
# survives a release.
CACHE_DIR = Path("/var/cache/techradar-avatars")

# Only these hosts may be proxied. Without an allow-list the endpoint would be
# an open fetch proxy: anyone could make our server request an arbitrary URL.
# Only hosts that actually answer from here. Hugging Face is deliberately
# absent: huggingface.co resolves to a poisoned address and its CDN times out,
# so allowing it would only buy a failed fetch and a 404 the browser caches away.
ALLOWED_HOSTS = frozenset(
    {
        "github.com",
        "avatars.githubusercontent.com",
        # Public image proxy. Hugging Face is unreachable from this host, but
        # wsrv.nl can fetch it and hands back the same bytes over a route that
        # does work, so model and org avatars stop degrading to monograms.
        "wsrv.nl",
    }
)

# Hosts we cannot reach directly but can reach through the image proxy.
_PROXIED_VIA = {"cdn-avatars.huggingface.co", "huggingface.co"}

MAX_BYTES = 512 * 1024
TIMEOUT = httpx.Timeout(10.0)

# The upstream answers with a redirect to the real CDN; httpx follows it, so the
# allow-list has to cover the destination too, which it does.

_GITHUB_AVATAR = "https://github.com/{owner}.png?size=128"


def github_avatar_url(owner: str) -> str | None:
    owner = (owner or "").strip()
    if not owner or "/" in owner or " " in owner:
        return None
    return _GITHUB_AVATAR.format(owner=owner)


def _cache_path(url: str) -> Path:
    digest = hashlib.sha256(url.encode()).hexdigest()
    return CACHE_DIR / digest[:2] / digest


def _guess_type(data: bytes) -> str:
    if data.startswith(b"\x89PNG"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"<svg") or b"<svg" in data[:200]:
        return "image/svg+xml"
    return "application/octet-stream"


def _resolve(url: str) -> str:
    """Rewrite github.com/{owner}.png to the CDN address it redirects to.

    github.com itself is unreachable from mainland hosts, but
    avatars.githubusercontent.com answers directly. The old flow depended on a
    redirect inside the image request, which cannot happen if the first hop
    never connects.

    This deliberately does not call api.github.com: the unauthenticated limit is
    60 requests an hour, and a sweep of a few hundred owners exhausted it.
    """
    match = re.fullmatch(r"https://github\.com/([A-Za-z0-9_.-]+)\.png(?:\?.*)?", url)
    if match:
        return f"https://avatars.githubusercontent.com/{match.group(1)}?size=128"

    parts = urlsplit(url)
    if (parts.hostname or "").lower() in _PROXIED_VIA:
        # Ask the proxy for a 128px PNG so the result is uniform and small.
        target = f"{parts.hostname}{parts.path}"
        return f"https://wsrv.nl/?url={quote(target, safe='')}&w=128&output=png"
    return url


def fetch_cached(url: str) -> tuple[bytes, str] | None:
    """Return (bytes, content_type) for `url`, using the disk cache first."""
    path = _cache_path(url)
    if path.exists():
        try:
            data = path.read_bytes()
            return data, _guess_type(data)
        except OSError:
            pass

    # Resolve first, then validate the *destination*: a source host with no
    # route (Hugging Face, github.com) is rewritten to one that does work, so
    # checking the original would reject a URL the proxy can actually fetch.
    target = _resolve(url)
    if not _host_allowed(target):
        return None

    data: bytes | None = None
    content_type = ""
    headers = {"User-Agent": "TechRadarBot/0.2.1"}
    # Two attempts: a slow CDN should not turn a permanent-looking 404 into the
    # initials fallback, because the browser will not ask again this session.
    for attempt in range(2):
        try:
            with httpx.Client(timeout=TIMEOUT, follow_redirects=True) as client:
                response = client.get(target, headers=headers)
            if response.status_code != 200:
                continue
            data = response.content
            if not data or len(data) > MAX_BYTES:
                data = None
                continue
            content_type = response.headers.get("content-type", "").split(";")[0].strip()
            break
        except (httpx.HTTPError, OSError) as exc:
            logger.info("avatar fetch failed for %s (try %s): %s", target, attempt + 1, type(exc).__name__)
    if data is None:
        return None

    if not content_type.startswith("image/"):
        content_type = _guess_type(data)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    except OSError:
        pass
    return data, content_type


def _host_allowed(url: str) -> bool:
    from urllib.parse import urlsplit

    parts = urlsplit(url)
    return parts.scheme == "https" and (parts.hostname or "") in ALLOWED_HOSTS
