"""Public avatar URLs derived from source identifiers.

Every URL is the source's own image endpoint, so the frontend never renders a
guessed or generated logo. If a source has no avatar the field stays ``None``
and the UI falls back to initials.
"""

from __future__ import annotations

GITHUB_AVATAR = "https://github.com/{owner}.png?size=128"
HF_AVATAR = "https://huggingface.co/api/organizations/{org}/avatar"


def project_avatar(owner: str | None) -> str | None:
    """GitHub account/org avatar (same image GitHub serves on the repo page)."""
    owner = (owner or "").strip()
    if not owner or "/" in owner or " " in owner:
        return None
    return GITHUB_AVATAR.format(owner=owner)


def model_avatar(model) -> str | None:
    """Hugging Face org avatar; the CDN URL is resolved at collection time."""
    return getattr(model, "avatar_url", None) or None
