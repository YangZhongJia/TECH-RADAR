"""Collect AI coding subscription plans.

The source is a maintained comparison dataset that quotes each vendor's own
pricing page and records the date it was verified. That provenance is why this
adapter copies fields verbatim instead of computing anything: a plan row has to
be checkable against the vendor's page, or the board is just rumour.

Per-token rates live in ``prices.py``. A plan is a flat monthly bundle, so it
belongs on its own board.
"""

from __future__ import annotations

from datetime import date
from typing import Any
from urllib.parse import urlparse

import httpx

from app.services.ingestion.base import FetchBatch, SourceAdapter

PLANS_URL = "https://whichcodingplan.com/pricing.json"

# CNY rows are converted with the dataset's own ECB rate so the ordering matches
# what the source publishes; the original figure is kept for display.
_REGION_HINTS = {"cn": "cn"}


def _region_of(vendor: dict[str, Any]) -> str:
    dims = vendor.get("dims") or {}
    regions = dims.get("region") or []
    if "cn" in regions and "global" not in regions:
        return "cn"
    # Chinese vendors commonly list both; the cheaper domestic tier is the one a
    # mainland reader is shopping for, so it is tagged separately below.
    if "cn" in regions:
        return "cn"
    return "global"


def _free_tier(vendor: dict[str, Any], plans: list[dict[str, Any]]) -> bool:
    dims = vendor.get("dims") or {}
    if dims.get("free_tier"):
        return True
    return any(float(plan.get("price_usd") or 0) == 0 for plan in plans)


class CodingPlanAdapter(SourceAdapter):
    source_key = "coding_plans"
    item_type = "plan"

    async def fetch(self, cursor: str | None = None) -> FetchBatch:
        async with httpx.AsyncClient(timeout=httpx.Timeout(30.0), follow_redirects=True) as client:
            response = await self._get(client, PLANS_URL)
        try:
            payload: dict[str, Any] = response.json()
        except ValueError:
            return FetchBatch(items=[], request_count=self.requests, notes=["套餐数据集返回的不是 JSON"])

        fx = (payload.get("fx") or {}).get("usd_cny")
        rate = float(fx) if isinstance(fx, int | float) and fx else 7.1
        verified_raw = payload.get("fetched")
        verified_at = None
        if isinstance(verified_raw, str):
            try:
                verified_at = date.fromisoformat(verified_raw[:10])
            except ValueError:
                verified_at = None

        items: list[dict[str, Any]] = []
        for vendor in payload.get("vendors") or []:
            if not isinstance(vendor, dict):
                continue
            vendor_id = str(vendor.get("id") or "").strip()
            vendor_name = str(vendor.get("name") or "").strip()
            if not vendor_id or not vendor_name:
                continue
            plans = [p for p in (vendor.get("plans") or []) if isinstance(p, dict)]
            if not plans:
                continue
            sources = [str(s) for s in (vendor.get("sources") or []) if str(s).startswith("http")]
            source_url = sources[0] if sources else None
            vendor_domain = urlparse(source_url).netloc.removeprefix("www.") if source_url else None
            region = _region_of(vendor)
            free = _free_tier(vendor, plans)

            for plan in plans:
                name = str(plan.get("plan") or "").strip()
                if not name:
                    continue
                price = plan.get("price_usd")
                # Chinese vendors publish only the yuan figure under price_cny;
                # reading just price_usd silently dropped every domestic plan.
                cny = plan.get("price_cny")
                original = plan.get("price_original")
                if isinstance(price, int | float):
                    price_usd = float(price)
                elif isinstance(cny, int | float):
                    price_usd = round(float(cny) / rate, 2)
                    original = f"¥{cny:g}"
                elif isinstance(original, str):
                    digits = "".join(ch for ch in original if ch.isdigit() or ch == ".")
                    price_usd = round(float(digits) / rate, 2) if digits else None
                else:
                    price_usd = None
                if price_usd is None:
                    continue
                items.append(
                    {
                        "vendor_id": vendor_id,
                        "vendor_name": vendor_name,
                        "plan_key": name,
                        "plan_name": name,
                        "region": region,
                        "category": vendor.get("category"),
                        "price_usd": round(price_usd, 2),
                        "price_original": original if isinstance(original, str) else None,
                        "billing": plan.get("billing"),
                        "included": plan.get("included"),
                        "limits": plan.get("limits"),
                        "overage": plan.get("overage"),
                        "reset": plan.get("reset"),
                        "notes": plan.get("notes"),
                        "free_tier": bool(free and price_usd == 0),
                        "source_url": source_url,
                        "vendor_domain": vendor_domain,
                        "verified_at": verified_at,
                    }
                )
        if not items:
            return FetchBatch(items=[], request_count=self.requests, notes=["套餐数据集没有可用条目"])
        return FetchBatch(items=items, request_count=self.requests)
