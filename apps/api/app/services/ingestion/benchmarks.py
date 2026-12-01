from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import httpx
import yaml

from app.services.ingestion.base import FetchBatch, SourceAdapter
from app.services.normalization import slugify

# Everything goes through api.github.com: raw.githubusercontent.com and github.com are
# unreachable from some mainland-China hosts, while the REST API answers fine.
EXPERIMENTS_API = "https://api.github.com/repos/SWE-bench/experiments/contents/evaluation/verified"
RAW_BASE = "https://api.github.com/repos/SWE-bench/experiments/contents/evaluation/verified"
TREE_BASE = "https://github.com/SWE-bench/experiments/tree/main/evaluation/verified"


class SWEBenchAdapter(SourceAdapter):
    """SWE-bench Verified leaderboard, read from the official experiments repository.

    Only the verified split and the published per-run metadata are used, so every score keeps its
    benchmark, agent version, model version, cost and source URL (RANKING_ALGORITHM.md §5-6).
    """

    source_key = "swebench"
    item_type = "benchmark"

    # Unauthenticated GitHub REST allows 60 requests/hour and each run costs one
    # listing entry plus one metadata read. 25 keeps a full run inside that budget.
    MAX_RUNS = 25

    async def fetch(self, cursor: str | None = None) -> FetchBatch:
        async with httpx.AsyncClient(timeout=httpx.Timeout(30.0)) as client:
            listing = await self._get(client, EXPERIMENTS_API)
            folders = [row["name"] for row in listing.json() if row.get("type") == "dir"]
            folders.sort(reverse=True)
            items: list[dict[str, Any]] = []
            for folder in folders[: self.MAX_RUNS]:
                try:
                    # `Accept: raw` returns the file body from the contents API, so no
                    # second host is involved. A 404 means the run has no metadata.
                    response = await self._get(
                        client,
                        f"{RAW_BASE}/{folder}/metadata.yaml",
                        accept="application/vnd.github.raw",
                        max_retries=1,
                    )
                except Exception:  # noqa: BLE001 - a run without metadata is skipped, not invented
                    continue
                meta = yaml.safe_load(response.text) or {}
                info = meta.get("info") or {}
                tags = meta.get("tags") or {}
                resolved = info.get("resolved")
                if resolved is None:
                    continue
                model_display = tags.get("model_display") or info.get("name") or folder
                raw_model = tags.get("model")
                if isinstance(raw_model, list):
                    raw_model = raw_model[0] if raw_model else None
                model_key = slugify(str(raw_model or model_display))
                items.append(
                    {
                        "folder": folder,
                        "resolved": float(resolved),
                        "model_display": str(model_display),
                        "model_key": str(model_key),
                        "model_org": tags.get("model_org") or "unknown",
                        "agent": tags.get("agent") or "unknown",
                        "agent_version": info.get("mini-swe-agent_version") or "",
                        "reasoning_effort": tags.get("reasoning_effort") or "",
                        "cost": info.get("cost"),
                        "instance_cost": info.get("instance_cost"),
                        "model_release_date": info.get("model_release_date"),
                        "source_url": f"{TREE_BASE}/{folder}",
                    }
                )
        return FetchBatch(items=items, request_count=self.requests)


def parse_swe_date(value: Any) -> datetime | None:
    if value is None:
        return None
    text = str(value)
    try:
        return datetime.strptime(text, "%Y%m%d").replace(tzinfo=UTC)
    except ValueError:
        return None
