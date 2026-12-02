"""Who is visiting: the client's real address, and whether it is a person.

Two problems this solves.

**The address.** The request reaches the API through Caddy, then nginx, then
uvicorn. Each hop appends to `X-Forwarded-For`, so the header is a list that any
client can prefix with a lie: a request claiming `X-Forwarded-For: 1.2.3.4` from
a real address arrives as `1.2.3.4, <real>`. Only the entries added by our own
proxies can be trusted, and the honest value is counted from the right, skipping
as many hops as we operate.

**The verdict.** A user agent is a self-description, so it is evidence, not
proof. The signals below are cheap and honest: known crawler names, an empty or
implausibly short UA, a UA that claims a browser but cannot be one, and
datacentre ranges. Each reason is recorded so an operator can disagree with the
call rather than having to trust a boolean.
"""

from __future__ import annotations

import ipaddress
import re

# Hops we control: Caddy, then nginx. Entries to the left of these were supplied
# by the client and are not evidence of anything.
TRUSTED_HOPS = 2

# Cloud and hosting ranges. Traffic from here is not necessarily malicious, but
# a browser rendering our SPA from a datacentre is almost always a crawler or a
# monitoring probe rather than a reader.
_DATACENTRE_NETS = [
    ipaddress.ip_network(cidr)
    for cidr in (
        "3.0.0.0/8", "13.32.0.0/15", "18.0.0.0/8", "34.0.0.0/8", "35.0.0.0/8",
        "43.128.0.0/10", "47.74.0.0/15", "52.0.0.0/8", "54.0.0.0/8",
        "81.68.0.0/14", "101.32.0.0/12", "119.28.0.0/15", "129.28.0.0/16",
        "140.82.0.0/16", "157.240.0.0/16", "162.0.0.0/8", "172.64.0.0/13",
        "185.199.108.0/22", "199.232.0.0/16", "203.208.0.0/16",
    )
]

_BOT_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"bot\b|bot/|_bot", re.I), "ua:bot"),
    (re.compile(r"spider|crawler|scraper|crawl", re.I), "ua:crawler"),
    (re.compile(r"headless|phantomjs|puppeteer|playwright|selenium", re.I), "ua:headless"),
    (re.compile(r"curl|wget|python-requests|python-urllib|aiohttp|httpx|go-http-client|java/", re.I), "ua:http-client"),
    (re.compile(r"monitor|uptime|pingdom|statuscake|lighthouse|gtmetrix|semrush|ahrefs|mj12|dotbot", re.I), "ua:monitor"),
    (re.compile(r"facebookexternalhit|slackbot|telegrambot|whatsapp|discordbot|twitterbot", re.I), "ua:preview"),
    (re.compile(r"scrapy|node-fetch|axios/|okhttp|libwww-perl", re.I), "ua:library"),
]

# A UA claiming a real browser must carry that browser's own markers; otherwise
# it is a script wearing a browser's name.
_BROWSER_CLAIMS = (
    ("chrome", re.compile(r"Chrome/\d+", re.I)),
    ("firefox", re.compile(r"Firefox/\d+", re.I)),
    ("safari", re.compile(r"Safari/\d+", re.I)),
    ("edge", re.compile(r"Edg/\d+", re.I)),
)


def client_ip(forwarded_for: str | None, peer: str | None) -> str | None:
    """The address the connection really came from.

    `X-Forwarded-For` is a comma-separated chain, appended to by each proxy. The
    rightmost entries are the ones our own hops wrote, so the client is the
    entry `TRUSTED_HOPS` from the right. Anything further left was supplied by
    the caller and is discarded.
    """
    if forwarded_for:
        parts = [p.strip() for p in forwarded_for.split(",") if p.strip()]
        if parts:
            index = len(parts) - TRUSTED_HOPS
            candidate = parts[index] if index >= 0 else parts[0]
            if _is_ip(candidate):
                return candidate
    return peer if peer and _is_ip(peer) else None


def _is_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return False
    return True


def _is_private(value: str) -> bool:
    try:
        addr = ipaddress.ip_address(value)
    except ValueError:
        return True
    return addr.is_private or addr.is_loopback or addr.is_link_local


def _is_datacentre(value: str) -> bool:
    try:
        addr = ipaddress.ip_address(value)
    except ValueError:
        return False
    if addr.version != 4:
        return False
    return any(addr in net for net in _DATACENTRE_NETS)


def classify(ip: str | None, user_agent: str | None) -> tuple[bool, str | None]:
    """Decide whether a visit looks human, and say why not.

    Returns `(is_bot, reason)`. The reason is a short machine tag so the admin
    UI can group visits without translating prose.
    """
    ua = (user_agent or "").strip()

    if not ua:
        return True, "ua:empty"

    # Known clients are named before the length check: "curl/8.4.0" is short but
    # the specific reason is more useful than "too short".
    for pattern, reason in _BOT_PATTERNS:
        if pattern.search(ua):
            return True, reason

    if len(ua) < 20:
        return True, "ua:short"

    # A browser UA that omits the browser's own token is spoofed.
    lowered = ua.lower()
    for name, pattern in _BROWSER_CLAIMS:
        if name in lowered and not pattern.search(ua):
            return True, f"ua:spoofed-{name}"

    # Our SPA needs a real rendering engine; a UA with no engine at all cannot
    # have executed it.
    if not re.search(r"AppleWebKit|Gecko|Trident|Presto|Chrome|Firefox|Safari", ua, re.I):
        return True, "ua:no-engine"

    if ip and _is_private(ip):
        return True, "ip:private"

    if ip and _is_datacentre(ip):
        return True, "ip:datacentre"

    return False, None
