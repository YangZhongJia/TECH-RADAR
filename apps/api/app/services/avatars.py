"""Public avatar URLs derived from source identifiers.

Every URL points at the source's own image — we never render a guessed or
generated logo. But the source hosts (github.com, cdn-avatars.huggingface.co)
time out for visitors in mainland China, which turned every avatar into two
grey letters. So the URL we hand the browser is our own proxy endpoint, and the
API fetches the real bytes server-side (see avatar_proxy). The image is still
the source's own; only the route changed.
"""

from __future__ import annotations

from urllib.parse import quote

GITHUB_AVATAR = "https://avatars.githubusercontent.com/{owner}?size=128"
HF_AVATAR = "https://huggingface.co/api/organizations/{org}/avatar"

# Our proxy. Relative so it works on any host and in dev.
PROXY_PATH = "/api/v1/avatar"


def _proxied(upstream: str) -> str:
    return f"{PROXY_PATH}?src={quote(upstream, safe='')}"


def project_avatar(owner: str | None) -> str | None:
    """GitHub account/org avatar, routed through our proxy."""
    owner = (owner or "").strip()
    if not owner or "/" in owner or " " in owner:
        return None
    return _proxied(GITHUB_AVATAR.format(owner=owner))


def model_avatar(model) -> str | None:
    """Hugging Face org avatar, routed through our proxy.

    The stored value is the CDN URL resolved at collection time; older rows may
    already hold a relative path, which is passed through untouched.
    """
    raw = getattr(model, "avatar_url", None)
    if not raw:
        return None
    if raw.startswith(("http://", "https://")):
        return _proxied(raw)
    return raw
