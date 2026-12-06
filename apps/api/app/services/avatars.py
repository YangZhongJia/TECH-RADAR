"""Public avatar URLs derived from source identifiers.

Every URL points at the source's own image — we never render a guessed or
generated logo. But the source hosts (github.com, cdn-avatars.huggingface.co)
time out for visitors in mainland China, which turned every avatar into two
grey letters. So the URL we hand the browser is our own proxy endpoint, and the
API fetches the real bytes server-side (see avatar_proxy). The image is still
the source's own; only the route changed.
"""

from __future__ import annotations

from urllib.parse import quote, urlsplit

GITHUB_AVATAR = "https://avatars.githubusercontent.com/{owner}?size=128"
HF_AVATAR = "https://huggingface.co/api/organizations/{org}/avatar"

# Our proxy. Relative so it works on any host and in dev.
PROXY_PATH = "/api/v1/avatar"


def _proxied(upstream: str) -> str:
    return f"{PROXY_PATH}?src={quote(upstream, safe='')}"


def project_avatar(owner: str | None, avatar_url: str | None = None) -> str | None:
    """GitHub account/org avatar, routed through our proxy.

    `avatar_url` is the URL the GitHub API reported for the owner. Prefer it:
    the login path (`avatars.githubusercontent.com/<login>`) returns a blank
    placeholder for accounts without a custom image, which reads as a broken
    icon, while the API URL carries the numeric id and always resolves.
    """
    if avatar_url and avatar_url.startswith("https://"):
        return _proxied(avatar_url)
    owner = (owner or "").strip()
    if not owner or "/" in owner or " " in owner:
        return None
    return _proxied(GITHUB_AVATAR.format(owner=owner))


# Hosts with no route from this deployment. Gravatar especially: a request to
# it hangs until timeout, so an empty field (the UI's monogram) is better than
# a round trip that cannot succeed. Hugging Face is not listed — the proxy
# reaches it through an image proxy, so those avatars do render.
_UNREACHABLE_AVATAR_HOSTS = ("gravatar.com", "hf.co", "hf-mirror.com")


def model_avatar(model) -> str | None:
    """Model or org avatar, routed through our proxy.

    The stored value is the CDN URL resolved at collection time; older rows may
    already hold a relative path, which is passed through untouched. A host we
    cannot reach returns None so the UI skips the request entirely.
    """
    raw = getattr(model, "avatar_url", None)
    if not raw:
        return None
    if raw.startswith(("http://", "https://")):
        host = (urlsplit(raw).hostname or "").lower()
        if any(host == h or host.endswith("." + h) for h in _UNREACHABLE_AVATAR_HOSTS):
            return None
        return _proxied(raw)
    return raw
