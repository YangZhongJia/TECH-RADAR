"""Which language the current request asked for.

Every text column exists once per language (``description_zh`` /
``description_en``). Serializers read the active language from here instead of
taking a parameter through a dozen call sites, so a route only has to set it
once per request.

Default is ``zh``: the site's audience is Chinese-speaking and an unparameterised
call should keep behaving exactly as before.
"""

from __future__ import annotations

from contextvars import ContextVar

_active: ContextVar[str] = ContextVar("content_language", default="zh")

# Content is collected and summarised in these two languages only. The UI can
# switch to ja/ru/vi, but the underlying copy has no third version, so those
# readers get English -- a script they can at least parse -- rather than Chinese.
SUPPORTED = ("zh", "en")
_ZH_PREFIXES = ("zh", "cn")


def set_language(code: str | None) -> None:
    """Set the request language from a query value or Accept-Language tag."""
    if not code:
        _active.set("zh")
        return
    lowered = code.strip().lower()
    if lowered.startswith(_ZH_PREFIXES):
        _active.set("zh")
    else:
        _active.set("en")


def current() -> str:
    return _active.get()


def pick(zh: str | None, en: str | None) -> str | None:
    """The column matching the active language, falling back to the other.

    A fallback beats an empty card: rows collected before the English columns
    existed have no ``_en`` value yet, and showing Chinese is better than
    showing nothing.
    """
    if current() == "en":
        return en or zh
    return zh or en
