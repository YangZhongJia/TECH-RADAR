from __future__ import annotations

import asyncio
import logging
import re
import urllib.parse
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger("techradar.collectors")

# RFC 9309 / robots convention: a crawler must identify itself and offer a
# contact an operator can actually reach to ask it to stop. The address is a
# setting, not a literal, so it never ships as a placeholder again.
USER_AGENT = f"TechRadarBot/0.2.4 (+https://www.chidan365.cn/about; contact: {settings.crawler_contact_email})"


@dataclass
class FetchBatch:
    items: list[dict[str, Any]]
    next_cursor: str | None = None
    has_more: bool = False
    request_count: int = 0
    source_updated_at: datetime | None = None
    notes: list[str] = field(default_factory=list)


class SourceAdapter:
    """Unified source adapter protocol (DATA_SOURCES.md §2)."""

    source_key: str = ""
    item_type: str = "repository"

    def __init__(self, token: str | None = None) -> None:
        self.token = token
        self.requests = 0

    def _headers(self) -> dict[str, str]:
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    async def _get(
        self,
        client: httpx.AsyncClient,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        max_retries: int = 4,
        accept: str | None = None,
    ) -> httpx.Response:
        headers = self._headers()
        if accept:
            headers["Accept"] = accept
        delay = 1.0
        last_exc: Exception | None = None
        for attempt in range(max_retries + 1):
            try:
                response = await client.get(url, params=params, headers=headers)
                self.requests += 1
                if response.status_code == 429 or response.status_code >= 500:
                    retry_after = response.headers.get("Retry-After")
                    wait = float(retry_after) if retry_after and retry_after.isdigit() else delay
                    if attempt < max_retries:
                        await asyncio.sleep(min(wait, 30))
                        delay = min(delay * 2, 30)
                        continue
                response.raise_for_status()
                return response
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_exc = exc
                if attempt < max_retries:
                    await asyncio.sleep(delay)
                    delay = min(delay * 2, 30)
                    continue
                raise
        raise last_exc or RuntimeError("request failed")

    async def _robots_allows(self, client: httpx.AsyncClient, url: str) -> bool:
        """True when robots.txt lets this bot fetch `url`.

        The site's own compliance page promises we honour robots, so the check
        has to exist rather than be assumed. A missing or unreadable robots.txt
        means "no rules published", which is allow; a 5xx means the site cannot
        answer, and we treat that as allow too so one broken host does not stop
        collection. Only an explicit Disallow for our path blocks us.
        """
        parsed = urllib.parse.urlsplit(url)
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        try:
            response = await client.get(
                robots_url,
                headers={"User-Agent": USER_AGENT},
                timeout=httpx.Timeout(10.0),
                follow_redirects=True,
            )
        except (httpx.TimeoutException, httpx.TransportError):
            return True
        if response.status_code >= 400:
            return True
        return _path_allowed(response.text, parsed.path or "/")

    async def fetch(self, cursor: str | None = None) -> FetchBatch:  # pragma: no cover - interface
        raise NotImplementedError

    async def health_check(self) -> dict[str, Any]:
        return {"ok": True, "checked_at": datetime.now(UTC).isoformat()}


def _path_allowed(robots: str, path: str) -> bool:
    """Evaluate `path` against robots.txt for our user agent.

    Implements the part of RFC 9309 that decides a single fetch: pick the group
    matching our token (falling back to `*`), then take the longest matching
    Allow/Disallow rule. Wildcards and `$` anchors are handled; anything else is
    ignored rather than guessed at.
    """
    token = USER_AGENT.split("/")[0].lower()
    groups: list[tuple[list[str], list[tuple[bool, str]]]] = []
    agents: list[str] = []
    rules: list[tuple[bool, str]] = []
    in_rules = False

    for raw in robots.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        field, _, value = line.partition(":")
        field = field.strip().lower()
        value = value.strip()
        if field == "user-agent":
            if in_rules:
                groups.append((agents, rules))
                agents, rules, in_rules = [], [], False
            agents.append(value.lower())
        elif field in ("allow", "disallow") and agents:
            in_rules = True
            rules.append((field == "allow", value))
    if agents:
        groups.append((agents, rules))

    mine = next((r for a, r in groups if token in a), None)
    if mine is None:
        mine = next((r for a, r in groups if "*" in a), [])
    if not mine:
        return True

    best_len = -1
    best_allow = True
    for allow, pattern in mine:
        if not pattern:
            continue
        if _robots_match(pattern, path):
            # Longest match wins; on a tie Allow beats Disallow.
            if len(pattern) > best_len or (len(pattern) == best_len and allow):
                best_len = len(pattern)
                best_allow = allow
    return best_allow


def _robots_match(pattern: str, path: str) -> bool:
    if not pattern:
        return False
    anchored = pattern.endswith("$")
    body = pattern[:-1] if anchored else pattern
    regex = ".*".join(re.escape(part) for part in body.split("*"))
    regex = "^" + regex + ("$" if anchored else "")
    return re.match(regex, path) is not None
