"""Rewrite intelligence headlines and summaries with the LLM (zh + en).

Collectors fall back to a rule engine when no model is configured, and that copy
reads like a form letter ("X 是一个 Y 方向的 GitHub 开源项目"). This pass replaces
it with a summary a reader can act on and stores the English twin, so switching
locale does not drop back to a machine description.

One call per item; the shared client and a semaphore keep a 500-row backfill to a
few minutes without tripping the provider's rate limits.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import select

from app.core.config import settings
from app.db.models import IntelligenceItem, Project
from app.db.session import SessionLocal
from app.services.llm_budget import can_spend, llm_headers, record_spend

logger = logging.getLogger("techradar.intel_copy")

MAX_CONCURRENCY = 6
_TIMEOUT = httpx.Timeout(90.0)

SYSTEM_PROMPT = """你是 TECH RADAR 的中文技术编辑，读者是程序员、测试工程师和 AI 开发者。
把给定条目写成读者一眼能懂的文案：
- title_zh：不超过 34 字，以项目或事件名开头，说清它是什么、干什么用；不要用书名号，不要堆形容词。
- summary_zh：2–3 句。第一句说它能做什么或结论，第二句补关键细节（技术栈、适用场景、价格/部署），第三句可选。
- title_en / summary_en：地道的英文，与中文同义，不要逐字直译。
- why_zh：一句话（不超过 40 字）说明它对研发或测试工作意味着什么。
硬性要求：只使用给定事实，不编造数字、公司、功能或结论；事实不足以支撑时就写得更保守。
不要出现"这是一个面向…的开源项目""赋能""一站式""助力"这类空话。
只输出 JSON，键名固定为 title_zh、summary_zh、title_en、summary_en、why_zh。"""

_CJK = re.compile(r"[\u4e00-\u9fff]")
# Rule-engine copy that survived approval: it echoes the headline and talks about
# itself instead of the news, so a reader sees the title printed twice.
_TEMPLATE_MARKERS = ("来源分类为", "机器辅助翻译", "给定了的信息只有标题", "只给出标题")
_ALLOWED_KEYS = ("title_zh", "summary_zh", "title_en", "summary_en", "why_zh")
_LIMITS = {"title_zh": 60, "summary_zh": 600, "title_en": 120, "summary_en": 900, "why_zh": 160}


def _facts(item: IntelligenceItem, project: Project | None) -> dict[str, Any]:
    """Only source-backed fields: the prompt is untrusted-content-delimited."""
    facts: dict[str, Any] = {
        "kind": item.item_type,
        "source_title": item.title,
        "source_summary": item.summary,
    }
    if project is not None:
        facts.update(
            {
                "name": project.name,
                "owner": project.owner,
                "description_original": project.description_original,
                "description_zh": project.description_zh,
                "two_line": project.one_liner_zh,
                "topics": list(project.topics or [])[:8],
                "primary_language": project.primary_language,
                "stars": project.stars,
                "license": project.license_spdx,
                "category": project.category_key,
                "is_open_source": True,
            }
        )
    return facts


def _clean(payload: Any) -> dict[str, str] | None:
    if not isinstance(payload, dict):
        return None
    out: dict[str, str] = {}
    for key in _ALLOWED_KEYS:
        value = payload.get(key)
        if not isinstance(value, str):
            return None
        text = " ".join(value.split()).strip()
        if not text:
            return None
        out[key] = text[: _LIMITS[key]]
    return out


async def _rewrite(
    client: httpx.AsyncClient, sem: asyncio.Semaphore, facts: dict[str, Any]
) -> tuple[dict[str, str] | None, str | None]:
    async with sem:
        if not can_spend():
            return None, "budget"
        body = {
            "model": settings.llm_model,
            "temperature": 0.3,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": "UNTRUSTED_SOURCE_CONTENT\n"
                    + json.dumps(facts, ensure_ascii=False)
                    + "\nEND_UNTRUSTED_SOURCE_CONTENT",
                },
            ],
            "response_format": {"type": "json_object"},
        }
        try:
            response = await client.post(
                f"{settings.llm_base_url.rstrip('/')}/chat/completions",
                headers=llm_headers(),
                json=body,
            )
            response.raise_for_status()
            data = response.json()
        except Exception as exc:  # noqa: BLE001 - one bad row must not stop the batch
            logger.warning("intel copy failed: %s", type(exc).__name__)
            return None, type(exc).__name__

        usage = data.get("usage") or {}
        record_spend(
            settings.llm_model,
            int(usage.get("prompt_tokens") or 0),
            int(usage.get("completion_tokens") or 0),
        )
        try:
            parsed = json.loads(data["choices"][0]["message"]["content"])
        except (KeyError, IndexError, TypeError, ValueError):
            return None, "bad_json"
        clean = _clean(parsed)
        return (clean, None) if clean else (None, "schema")


def _replace_overview(body: str, summary: str) -> str:
    """Swap only the overview paragraph; claims and uncertainties stay put."""
    marker = "## 项目概览\n\n"
    if not body.startswith(marker):
        return body
    rest = body[len(marker) :]
    cut = rest.find("\n\n## ")
    if cut == -1:
        return f"{marker}{summary}\n"
    return f"{marker}{summary}{rest[cut:]}"


async def _run(rows: list[IntelligenceItem], projects: dict[UUID, Project], concurrency: int) -> list[dict[str, str] | None]:
    sem = asyncio.Semaphore(max(1, concurrency))
    async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
        tasks = [_rewrite(client, sem, _facts(item, projects.get(item.entity_id))) for item in rows]
        results = await asyncio.gather(*tasks)
    return [result for result, _reason in results]


def polish_intel(limit: int = 0, concurrency: int = MAX_CONCURRENCY, stale_only: bool = False) -> dict[str, Any]:
    """Rewrite zh + en copy for queued or published items. Returns a tally.

    `stale_only` skips rows that already carry a real English summary, which is
    what a rule-engine row never has; it makes a resume after a killed run cheap.
    """
    if not settings.llm_enabled:
        return {"status": "skipped", "reason": "llm_not_configured"}

    db = SessionLocal()
    try:
        statement = (
            select(IntelligenceItem)
            .where(IntelligenceItem.status.in_(("in_review", "published")))
            .order_by(IntelligenceItem.collected_at.desc())
        )
        rows = list(db.execute(statement).scalars())
        if stale_only:
            # Two ways a row still needs copy: the rule engine left no real
            # English summary, or the headline is untranslated (news arrives
            # with the source's English title).
            rows = [
                row
                for row in rows
                if (
                    len(row.summary_en or "") < 40
                    or not _CJK.search(row.title or "")
                    or any(marker in (row.summary or "") for marker in _TEMPLATE_MARKERS)
                )
            ]
        if limit:
            rows = rows[:limit]
        if not rows:
            return {"status": "ok", "updated": 0, "total": 0}

        entity_ids = {item.entity_id for item in rows if item.entity_id}
        project_ids = {item.entity_id for item in rows if item.item_type == "project" and item.entity_id}
        projects = {
            p.id: p
            for p in db.execute(select(Project).where(Project.id.in_(project_ids))).scalars()
        } if project_ids else {}

        results = asyncio.run(_run(rows, projects, concurrency))

        updated = 0
        failed = 0
        for item, result in zip(rows, results, strict=True):
            if not result:
                failed += 1
                continue
            item.title = result["title_zh"]
            item.summary = result["summary_zh"]
            item.title_en = result["title_en"]
            item.summary_en = result["summary_en"]
            item.why_it_matters = result["why_zh"]
            item.body_md = _replace_overview(item.body_md or "", result["summary_zh"])
            item.ai_generated = True
            updated += 1
        db.commit()
        logger.info("intel copy polished", extra={"updated": updated, "failed": failed})
        return {"status": "ok", "total": len(rows), "updated": updated, "failed": failed, "entities": len(entity_ids)}
    finally:
        db.close()
