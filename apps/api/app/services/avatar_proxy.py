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
from pathlib import Path

import httpx

logger = logging.getLogger("techradar.avatars")

# Where the bytes live. Mounted as a volume so a redeploy does not re-fetch
# every avatar; losing it only costs one round trip per image.
CACHE_DIR = Path("/tmp/techradar-avatars")

# Only these hosts may be proxied. Without an allow-list the endpoint would be
# an open fetch proxy: anyone could make our server request an arbitrary URL.
ALLOWED_HOSTS = frozenset(
    {
        "github.com",
        "avatars.githubusercontent.com",
        "cdn-avatars.huggingface.co",
        "huggingface.co",
    }
)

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


def fetch_cached(url: str) -> tuple[bytes, str] | None:
    """Return (bytes, content_type) for `url`, using the disk cache first."""
    path = _cache_path(url)
    if path.exists():
        try:
            return path.read_bytes(), _guess_type(path.read_bytes())
        except OSError:
            pass

    if not _host_allowed(url):
        return None
    try:
        with httpx.Client(timeout=TIMEOUT, follow_redirects=True) as client:
            response = client.get(url, headers={"User-Agent": "TechRadarBot/0.2"})
        if response.status_code != 200:
            return None
        data = response.content
        if not data or len(data) > MAX_BYTES:
            return None
        content_type = response.headers.get("content-type", "").split(";")[0].strip()
        if not content_type.startswith("image/"):
            content_type = _guess_type(data)
    except (httpx.HTTPError, OSError) as exc:
        logger.info("avatar fetch failed for %s: %s", url, type(exc).__name__)
        return None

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
