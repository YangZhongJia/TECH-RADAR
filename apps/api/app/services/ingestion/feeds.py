from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from typing import Any

import httpx

from app.services.ingestion.base import FetchBatch, SourceAdapter
from app.services.normalization import classify, content_hash

HN_API = "https://hacker-news.firebaseio.com/v0"
ARXIV_API = "https://export.arxiv.org/api/query"
HF_API = "https://huggingface.co/api"
# huggingface.co is blocked on some mainland-China hosts; hf-mirror.com serves the
# same public API, so fall back to it when the primary host does not answer.
HF_API_MIRROR = "https://hf-mirror.com/api"


class HackerNewsAdapter(SourceAdapter):
    source_key = "hackernews"
    item_type = "discussion"

    async def fetch(self, cursor: str | None = None) -> FetchBatch:
        items: list[dict[str, Any]] = []
        async with httpx.AsyncClient(timeout=httpx.Timeout(20.0)) as client:
            for feed in ("topstories", "showstories", "askstories"):
                response = await self._get(client, f"{HN_API}/{feed}.json")
                ids = response.json()[:20]
                for item_id in ids:
                    detail = await self._get(client, f"{HN_API}/item/{item_id}.json")
                    data = detail.json() or {}
                    if not data.get("title"):
                        continue
                    items.append(
                        {
                            "id": str(item_id),
                            "title": data.get("title"),
                            "url": data.get("url") or f"https://news.ycombinator.com/item?id={item_id}",
                            "score": data.get("score"),
                            "comments": data.get("descendants"),
                            "author": data.get("by"),
                            "time": data.get("time"),
                            "feed": feed,
                        }
                    )
        return FetchBatch(items=items, request_count=self.requests)


class HuggingFaceAdapter(SourceAdapter):
    source_key = "huggingface"
    item_type = "model"

    async def fetch(self, cursor: str | None = None) -> FetchBatch:
        params = {
            "sort": "likes7d",
            "direction": -1,
            "limit": 30,
            "full": "true",
            "filter": "text-generation",
        }
        items = []
        avatars: dict[str, str | None] = {}
        async with httpx.AsyncClient(timeout=httpx.Timeout(25.0)) as client:
            api = HF_API
            try:
                response = await self._get(client, f"{api}/models", params=params, max_retries=0)
            except (httpx.TimeoutException, httpx.TransportError):
                api = HF_API_MIRROR
                response = await self._get(client, f"{api}/models", params=params)
            data = response.json()
            for model in data:
                model_id = model.get("id") or ""
                author = model_id.partition("/")[0]
                if author and author not in avatars:
                    try:
                        avatars[author] = await self._org_avatar(client, author, api)
                    except Exception:  # noqa: BLE001 - a missing avatar must not drop the model
                        avatars[author] = None
                items.append(
                    {
                        "id": model_id,
                        "downloads": model.get("downloads"),
                        "likes": model.get("likes"),
                        "pipeline_tag": model.get("pipeline_tag"),
                        "tags": model.get("tags") or [],
                        "created_at": model.get("createdAt"),
                        "last_modified": model.get("lastModified"),
                        "license": _license_of(model),
                        "avatar_url": avatars.get(author),
                    }
                )
        return FetchBatch(items=items, request_count=self.requests)

    async def _org_avatar(self, client: httpx.AsyncClient, org: str, api: str = HF_API) -> str | None:
        """Hugging Face publishes org avatars through its own JSON endpoint.

        A missing avatar is normal (not every account uploaded one), so any
        failure here is ignored instead of failing the whole collection run.
        """
        try:
            response = await self._get(client, f"{api}/organizations/{org}/avatar", max_retries=1)
            url = response.json().get("avatarUrl")
        except Exception:
            return None
        return url if isinstance(url, str) and url.startswith("https://") else None


class ArxivAdapter(SourceAdapter):
    source_key = "arxiv"
    item_type = "paper"

    CATEGORIES = ("cs.AI", "cs.CL", "cs.SE", "cs.LG")

    async def fetch(self, cursor: str | None = None) -> FetchBatch:
        query = " OR ".join(f"cat:{cat}" for cat in self.CATEGORIES)
        params = {
            "search_query": query,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
            "max_results": 20,
        }
        async with httpx.AsyncClient(timeout=httpx.Timeout(25.0)) as client:
            response = await self._get(client, ARXIV_API, params=params, accept="application/atom+xml")
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        root = ET.fromstring(response.text)
        items: list[dict[str, Any]] = []
        for entry in root.findall("atom:entry", ns):
            items.append(
                {
                    "id": (entry.findtext("atom:id", default="", namespaces=ns) or "").rsplit("/", 1)[-1],
                    "title": (entry.findtext("atom:title", default="", namespaces=ns) or "").strip(),
                    "summary": (entry.findtext("atom:summary", default="", namespaces=ns) or "").strip(),
                    "published": entry.findtext("atom:published", default=None, namespaces=ns),
                    "authors": [
                        a.findtext("atom:name", default="", namespaces=ns)
                        for a in entry.findall("atom:author", ns)
                    ][:6],
                    "categories": [c.get("term") for c in entry.findall("atom:category", ns)],
                    "url": entry.findtext("atom:id", default="", namespaces=ns),
                }
            )
        return FetchBatch(items=items, request_count=self.requests)


def normalize_article(source_key: str, item: dict[str, Any]) -> dict[str, Any]:
    if source_key == "ai_news":
        summary = item.get("summary") or ""
        return {
            "external_id": item["id"],
            "title_original": item.get("title") or "",
            "canonical_url": item["url"],
            "author": item.get("outlet"),
            "published_at": (
                datetime.fromisoformat(item["published"]) if item.get("published") else None
            ),
            "category_key": "ai",
            "score": None,
            "comments": None,
            "hash": content_hash(item.get("title") or "", item["url"]),
            "summary": summary,
        }
    if source_key == "hackernews":
        published = datetime.fromtimestamp(item["time"], tz=UTC) if item.get("time") else None
        title = item.get("title") or ""
        summary = f"Hacker News 社区讨论，{item.get('score') or 0} 分、{item.get('comments') or 0} 条评论。"
        return {
            "external_id": item["id"],
            "title_original": title,
            "canonical_url": item["url"],
            "author": item.get("author"),
            "published_at": published,
            "category_key": classify(title, summary),
            "score": item.get("score"),
            "comments": item.get("comments"),
            "hash": content_hash(title, item["url"], str(item.get("score"))),
            "summary": summary,
        }
    title = item.get("title") or ""
    summary = (item.get("summary") or "")[:400]
    published = None
    if item.get("published"):
        try:
            published = datetime.fromisoformat(item["published"].replace("Z", "+00:00")).astimezone(UTC)
        except ValueError:
            published = None
    return {
        "external_id": item["id"],
        "title_original": title,
        "canonical_url": item.get("url") or f"https://arxiv.org/abs/{item['id']}",
        "author": ", ".join(item.get("authors") or []) or None,
        "published_at": published,
        "category_key": "research",
        "score": None,
        "comments": None,
        "hash": content_hash(title, summary),
        "summary": summary,
    }


def _license_of(model: dict[str, Any]) -> str | None:
    for tag in model.get("tags") or []:
        if tag.startswith("license:"):
            return tag.split(":", 1)[1]
    card = model.get("cardData") or {}
    return card.get("license")


class AINewsAdapter(SourceAdapter):
    """Headlines about AI and large models, from publisher RSS feeds.

    Hacker News covers what developers are discussing; this covers what the
    trade press is reporting. Both matter and they rarely overlap. Feeds are
    read in one pass and merged, so a story carried by two outlets still enters
    once per outlet (the pipeline dedupes on canonical URL).
    """

    source_key = "ai_news"
    item_type = "ai_news"

    # Publisher feeds only: aggregators would double-count what HN already gives us.
    FEEDS = (
        ("TechCrunch AI", "https://techcrunch.com/category/artificial-intelligence/feed/"),
        ("VentureBeat AI", "https://venturebeat.com/category/ai/feed/"),
        ("The Verge AI", "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml"),
        ("MIT Tech Review", "https://www.technologyreview.com/feed/"),
    )

    async def fetch(self, cursor: str | None = None) -> FetchBatch:
        items: list[dict[str, Any]] = []
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(20.0),
            headers={"User-Agent": "TECH-RADAR/1.0 (+https://www.chidan365.cn)"},
        ) as client:
            for outlet, url in self.FEEDS:
                try:
                    response = await self._get(client, url, accept="application/rss+xml")
                except Exception:  # noqa: BLE001 - one dead feed must not stop the rest
                    continue
                items.extend(self._parse(response.text, outlet))
        # Newest first, capped: a day's news, not an archive.
        items.sort(key=lambda i: i.get("published") or "", reverse=True)
        return FetchBatch(items=items[:40], request_count=self.requests)

    def _parse(self, text: str, outlet: str) -> list[dict[str, Any]]:
        """Read RSS 2.0 or Atom without a feed library.

        Both shapes appear across these four outlets; a small reader is cheaper
        than a dependency for two element names.
        """
        try:
            root = ET.fromstring(text)
        except ET.ParseError:
            return []
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        out: list[dict[str, Any]] = []
        entries = root.findall(".//item") or root.findall(".//atom:entry", ns)
        for entry in entries:
            title = (entry.findtext("title") or entry.findtext("atom:title", default="", namespaces=ns) or "").strip()
            link = entry.findtext("link")
            if not link:
                node = entry.find("atom:link", ns)
                link = node.get("href") if node is not None else None
            if not title or not link:
                continue
            published = (
                entry.findtext("pubDate")
                or entry.findtext("atom:published", default=None, namespaces=ns)
                or entry.findtext("atom:updated", default=None, namespaces=ns)
            )
            summary = (
                entry.findtext("description")
                or entry.findtext("atom:summary", default="", namespaces=ns)
                or ""
            )
            out.append(
                {
                    "id": link,
                    "title": title,
                    "url": link,
                    "published": _rfc822_to_iso(published),
                    "summary": _strip_tags(summary)[:400],
                    "outlet": outlet,
                }
            )
        return out


def _strip_tags(value: str) -> str:
    return re.sub(r"<[^>]+>", "", value or "").replace("&nbsp;", " ").strip()


def _rfc822_to_iso(value: str | None) -> str | None:
    """RSS dates are RFC 822; the rest of the pipeline speaks ISO 8601."""
    if not value:
        return None
    for fmt in ("%a, %d %b %Y %H:%M:%S %z", "%a, %d %b %Y %H:%M:%S %Z"):
        try:
            return datetime.strptime(value.strip(), fmt).astimezone(UTC).isoformat()
        except ValueError:
            continue
    return None
