from __future__ import annotations

import asyncio
import re
import time
from datetime import UTC, datetime
from typing import Any

import httpx

from app.services.ingestion.base import FetchBatch, SourceAdapter
from app.services.normalization import classify

TRENDING_URL = "https://github.com/trending"
# Topic spread across the site's own categories, so every section of the product
# gets real projects rather than only the AI corner of GitHub.
SEARCH_TOPICS = [
    "ai-agent",
    "llm",
    "mcp",
    "rag",
    "testing",
    "automation",
    "developer-tools",
    "security",
    "developer-experience",
    "cli",
    "self-hosted",
    "observability",
    "database",
    "frontend",
    "data-engineering",
    "devops",
]

# Three pages per topic (~90 repos each) is the smallest depth that reaches past
# the star-sorted top-30 that every previous run already ingested.
SEARCH_PAGES = 3


class GitHubAdapter(SourceAdapter):
    """GitHub REST API + public trending page (DATA_SOURCES.md §3).

    Trending gives the platform a real "today" delta; the REST API gives canonical
    metadata, licence and archive state. Nothing here is invented: a missing field stays null.
    """

    source_key = "github"
    item_type = "repository"

    def _parse_trending(self, html: str, window: str) -> list[dict[str, Any]]:
        rows = re.findall(r'<article class="Box-row">(.*?)</article>', html, re.S)
        out: list[dict[str, Any]] = []
        for row in rows:
            match = re.search(r'<h2[^>]*>[\s\S]*?href="/([^"/]+/[^"/]+)"', row)
            if not match:
                continue
            full_name = match.group(1)
            if full_name.count("/") != 1:
                continue
            desc = re.search(r'<p class="col-9[^"]*">\s*(.*?)\s*</p>', row, re.S)
            language = re.search(r'itemprop="programmingLanguage">(.*?)</span>', row)
            stars = re.search(r'/stargazers"[\s\S]*?>\s*([\d,\.k]+)\s*</a>', row)
            forks = re.search(r'/forks"[\s\S]*?>\s*([\d,\.k]+)\s*</a>', row)
            delta = re.search(r"([\d,]+)\s+stars\s+(?:today|this week|this month)", row)
            out.append(
                {
                    "full_name": full_name.strip(),
                    "description": _strip_tags(desc.group(1)) if desc else "",
                    "language": language.group(1).strip() if language else None,
                    "stars": _parse_count(stars.group(1)) if stars else None,
                    "forks": _parse_count(forks.group(1)) if forks else None,
                    "delta": _parse_count(delta.group(1)) if delta else None,
                    "window": window,
                }
            )
        return out

    async def fetch(self, cursor: str | None = None) -> FetchBatch:
        notes: list[str] = []
        trending: list[dict[str, Any]] = []
        async with httpx.AsyncClient(timeout=httpx.Timeout(20.0), follow_redirects=True) as client:
            # The trending page is HTML on github.com, which some networks resolve
            # to a poisoned address and time out on, while api.github.com stays
            # fast. Trending is a bonus: losing it must not take the search
            # catalogue down with it, so each window degrades to a note.
            #
            # This is the one HTML fetch in the project, so it is the one place
            # robots.txt has to be consulted. The compliance page promises it.
            robots_ok = await self._robots_allows(client, TRENDING_URL)
            if not robots_ok:
                notes.append("GitHub 趋势页：robots.txt 不允许抓取，已跳过")
            else:
                for window in ("daily", "weekly"):
                    try:
                        response = await self._get(
                            client,
                            TRENDING_URL,
                            params={"since": window},
                            accept="text/html",
                            max_retries=0,
                        )
                    except (httpx.TimeoutException, httpx.TransportError) as exc:
                        notes.append(f"GitHub 趋势页（{window}）不可达：{type(exc).__name__}")
                        continue
                    trending.extend(self._parse_trending(response.text, window))

            seen = {row["full_name"] for row in trending}
            search_items: list[dict[str, Any]] = []
            # Unauthenticated search allows 10 requests/minute, 30/hour. One page
            # per topic only ever returns the same top-30, so a re-run adds
            # nothing; paging walks deeper into each topic until the hourly
            # bucket is nearly spent, and the caller keeps whatever landed.
            for topic in SEARCH_TOPICS:
                for page in range(1, SEARCH_PAGES + 1):
                    response = await self._get(
                        client,
                        "https://api.github.com/search/repositories",
                        params={
                            "q": f"topic:{topic} stars:>300 pushed:>2025-01-01",
                            "sort": "stars",
                            "per_page": 30,
                            "page": page,
                        },
                    )
                    data = response.json()
                    items = data.get("items", [])
                    for item in items:
                        if item["full_name"] in seen:
                            continue
                        search_items.append(_rest_item(item))
                        seen.add(item["full_name"])
                    remaining = response.headers.get("x-ratelimit-remaining")
                    if remaining == "0":
                        # The minute bucket is empty; paging is worth a short wait,
                        # otherwise one cold minute truncates the whole run.
                        wait = 61
                        reset = response.headers.get("x-ratelimit-reset")
                        if reset and reset.isdigit():
                            wait = max(2, min(61, int(reset) - int(time.time()) + 1))
                        notes.append(f"GitHub 搜索配额用尽，{wait} 秒后继续")
                        await asyncio.sleep(wait)
                    else:
                        # Search has a separate, stricter bucket than the core API.
                        await asyncio.sleep(6)
                    if len(items) < 30:
                        break  # last page for this topic

        items = trending + search_items
        if not items:
            notes.append("GitHub 未返回任何项目")
        return FetchBatch(items=items, request_count=self.requests, notes=notes)


def _rest_item(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "full_name": item["full_name"],
        "description": item.get("description") or "",
        "language": item.get("language"),
        "stars": item.get("stargazers_count"),
        "forks": item.get("forks_count"),
        "open_issues": item.get("open_issues_count"),
        "homepage": item.get("homepage"),
        "license": (item.get("license") or {}).get("spdx_id"),
        "topics": item.get("topics") or [],
        "pushed_at": item.get("pushed_at"),
        "archived": item.get("archived", False),
        "html_url": item.get("html_url"),
        "owner_avatar_url": (item.get("owner") or {}).get("avatar_url"),
        "id": str(item.get("id")),
        "delta": None,
        "window": "search",
    }


def normalize_github(item: dict[str, Any]) -> dict[str, Any]:
    full_name = item["full_name"]
    owner, _, name = full_name.partition("/")
    description = item.get("description") or ""
    topics = item.get("topics") or []
    category = classify(description, " ".join(topics), name)
    pushed_at = item.get("pushed_at")
    return {
        "full_name": full_name,
        "name": name,
        "owner": owner,
        "owner_avatar_url": item.get("owner_avatar_url")
        or (item.get("owner") or {}).get("avatar_url"),
        "description": description,
        "repository_url": item.get("html_url") or f"https://github.com/{full_name}",
        "homepage_url": item.get("homepage") or None,
        "language": item.get("language"),
        "topics": topics[:12],
        "stars": item.get("stars"),
        "forks": item.get("forks"),
        "open_issues": item.get("open_issues"),
        "license_spdx": item.get("license") or None,
        "pushed_at": _parse_dt(pushed_at),
        "archived": bool(item.get("archived")),
        "category_key": category,
        "delta": item.get("delta"),
        "window": item.get("window"),
        "external_id": item.get("id") or full_name,
    }


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)
    except ValueError:
        return None


def _strip_tags(value: str) -> str:
    text = re.sub(r"<[^>]+>", " ", value)
    text = re.sub(r"&amp;", "&", text)
    text = re.sub(r"&#39;|&quot;", "'", text)
    return re.sub(r"\s+", " ", text).strip()


def _parse_count(value: str) -> int | None:
    text = value.strip().replace(",", "")
    try:
        if text.endswith("k"):
            return int(float(text[:-1]) * 1000)
        return int(float(text))
    except ValueError:
        return None
