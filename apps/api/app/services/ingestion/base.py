from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import httpx

logger = logging.getLogger("techradar.collectors")

USER_AGENT = "TechRadarBot/0.1 (+https://github.com/tech-radar; contact: admin@techradar.local)"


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

    async def fetch(self, cursor: str | None = None) -> FetchBatch:  # pragma: no cover - interface
        raise NotImplementedError

    async def health_check(self) -> dict[str, Any]:
        return {"ok": True, "checked_at": datetime.now(UTC).isoformat()}
