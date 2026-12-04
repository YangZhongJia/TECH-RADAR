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

import httpx

from app.core.config import settings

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


def _resolve(url: str) -> str:
    """Turn a github.com/{owner}.png URL into its CDN address.

    github.com is unreachable from mainland hosts while api.github.com and
    avatars.githubusercontent.com both answer, so the redirect that used to
    happen inside the image request has to be done explicitly. The API returns
    the CDN URL for the same avatar; anything that is not this exact shape is
    returned untouched.
    """
    match = re.fullmatch(r"https://github\.com/([A-Za-z0-9_.-]+)\.png(?:\?.*)?", url)
    if not match:
        return url

    owner = match.group(1)
    headers = {"User-Agent": "TechRadarBot/0.2.1", "Accept": "application/vnd.github+json"}
    if settings.github_token:
        headers["Authorization"] = f"Bearer {settings.github_token}"
    try:
        with httpx.Client(timeout=httpx.Timeout(12.0), follow_redirects=True) as client:
            response = client.get(f"https://api.github.com/users/{owner}", headers=headers)
        if response.status_code != 200:
            return url
        resolved = response.json().get("avatar_url")
        if not isinstance(resolved, str) or not resolved.startswith("https://"):
            return url
        return resolved
    except (httpx.HTTPError, ValueError, OSError) as exc:
        logger.info("avatar resolve failed for %s: %s", owner, type(exc).__name__)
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

    if not _host_allowed(url):
        return None

    # github.com is blocked on some networks; ask the API for the CDN address.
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
