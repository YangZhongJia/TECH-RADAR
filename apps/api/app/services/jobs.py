from __future__ import annotations

import asyncio
import logging
from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import (
    DailyReport,
    DailyReportItem,
    IntelligenceItem,
)
from app.db.session import SessionLocal
from app.services.ingestion.benchmarks import SWEBenchAdapter
from app.services.ingestion.feeds import ArxivAdapter, HackerNewsAdapter, HuggingFaceAdapter
from app.services.ingestion.github import GitHubAdapter
from app.services.ingestion.pipeline import (
    create_intelligence_for_article,
    create_intelligence_for_project,
    finish_run,
    get_or_create_source,
    refresh_benchmark_ranks,
    start_run,
    upsert_agent_from_project,
    upsert_article,
    upsert_benchmark_result,
    upsert_coding_plan,
    upsert_model,
    upsert_model_price,
    upsert_project,
    upsert_raw,
)
from app.services.ingestion.plans import CodingPlanAdapter
from app.services.ingestion.prices import ModelPriceAdapter
from app.services.ranking import compute_rankings

logger = logging.getLogger("techradar.jobs")

SOURCE_META = {
    "github": ("GitHub", "https://github.com"),
    "huggingface": ("Hugging Face", "https://huggingface.co"),
    "hackernews": ("Hacker News", "https://news.ycombinator.com"),
    "arxiv": ("arXiv", "https://arxiv.org"),
    "swebench": ("SWE-bench", "https://www.swebench.com"),
    "model_prices": ("LiteLLM 价格目录", "https://github.com/BerriAI/litellm"),
    "coding_plans": ("AI 编程套餐对比", "https://whichcodingplan.com"),
}

BENCHMARK_META = {
    "swebench_verified": {
        "name": "SWE-bench Verified",
        "domain": "software-engineering",
        "publisher": "SWE-bench team (Princeton / Stanford)",
        "methodology_url": "https://www.swebench.com/SWE-bench/",
        "description": "500 个经人工验证的真实 GitHub issue 修复任务，官方实验仓库发布的解决率。",
    }
}

SHANGHAI = ZoneInfo(settings.timezone)


def _adapter_for(key: str):
    if key == "github":
        return GitHubAdapter(token=settings.github_token or None)
    if key == "huggingface":
        return HuggingFaceAdapter(token=settings.huggingface_token or None)
    if key == "hackernews":
        return HackerNewsAdapter()
    if key == "arxiv":
        return ArxivAdapter()
    if key == "swebench":
        return SWEBenchAdapter()
    if key == "model_prices":
        return ModelPriceAdapter()
    if key == "coding_plans":
        return CodingPlanAdapter()
    raise ValueError(f"unknown source {key}")


def run_collection(source_key: str, trigger: str = "schedule") -> dict[str, Any]:
    """Run one source end to end. A failing source never blocks the others."""
    db: Session = SessionLocal()
    try:
        name, base_url = SOURCE_META[source_key]
        source = get_or_create_source(db, source_key, name, base_url)
        if not source.enabled:
            return {"source": source_key, "status": "disabled"}
        run = start_run(db, source, trigger)
        adapter = _adapter_for(source_key)
        now = datetime.now(UTC)
        counters = {"read_count": 0, "created_count": 0, "updated_count": 0, "skipped_count": 0, "failed_count": 0}
        try:
            batch = asyncio.run(adapter.fetch())
            counters["read_count"] = len(batch.items)
            for item in batch.items:
                try:
                    if source_key == "github":
                        upsert_raw(db, source, item["full_name"], "repository", f"https://github.com/{item['full_name']}", item, None)
                        project, created = upsert_project(db, source, item, now=now)
                        if created:
                            counters["created_count"] += 1
                        else:
                            counters["updated_count"] += 1
                        upsert_agent_from_project(db, project, now)
                        create_intelligence_for_project(db, project, now)
                    elif source_key == "model_prices":
                        if upsert_model_price(db, item, now):
                            counters["created_count"] += 1
                        else:
                            counters["updated_count"] += 1
                    elif source_key == "coding_plans":
                        if upsert_coding_plan(db, item, now):
                            counters["created_count"] += 1
                        else:
                            counters["updated_count"] += 1
                    elif source_key == "swebench":
                        counters["updated_count"] += upsert_benchmark_result(db, item, now)
                    elif source_key == "huggingface":
                        if upsert_model(db, item, now):
                            counters["updated_count"] += 1
                        else:
                            counters["skipped_count"] += 1
                    else:
                        upsert_raw(db, source, item["id"], adapter.item_type, item.get("url"), item, None)
                        article, created = upsert_article(db, source, item, now)
                        if created:
                            counters["created_count"] += 1
                        else:
                            counters["updated_count"] += 1
                        create_intelligence_for_article(db, source, article, now)
                    db.commit()
                except Exception as exc:  # noqa: BLE001 - per-item isolation
                    db.rollback()
                    counters["failed_count"] += 1
                    logger.warning("item failed", extra={"source_code": source_key, "error_code": type(exc).__name__})
            status = "succeeded" if counters["failed_count"] == 0 else "partial"
            source.status = "healthy"
            source.last_success_at = datetime.now(UTC)
            source.last_error = None
            finish_run(db, run, status=status, requests=adapter.requests, **counters)
            return {"source": source_key, "status": status, **counters, "notes": batch.notes}
        except Exception as exc:  # noqa: BLE001 - source isolation
            db.rollback()
            source.status = "degraded"
            source.last_error_at = datetime.now(UTC)
            source.last_error = str(exc)[:500]
            finish_run(db, run, status="failed", error_summary=str(exc)[:500], **counters)
            logger.exception("collection failed", extra={"source_code": source_key})
            return {"source": source_key, "status": "failed", "error": str(exc)[:300]}
    finally:
        db.close()


def run_all_collections(trigger: str = "schedule") -> list[dict[str, Any]]:
    results = []
    for key in SOURCE_META:
        results.append(run_collection(key, trigger))
    session = SessionLocal()
    try:
        refresh_benchmark_ranks(session)
    finally:
        session.close()
    compute_rankings(SessionLocal())
    return results


def build_daily_report(report_date: date | None = None) -> dict[str, Any]:
    """Build a draft digest for a Shanghai natural day (DATA_SOURCES.md §7).

    Defaults to *today* in Shanghai. The scheduled run fires at 23:55 local, so
    "today" is the day that just finished collecting; defaulting to yesterday
    there produced a digest that was always one day behind.
    """
    db: Session = SessionLocal()
    try:
        if report_date is None:
            report_date = datetime.now(SHANGHAI).date()
        start_local = datetime.combine(report_date, datetime.min.time(), tzinfo=SHANGHAI)
        start = start_local.astimezone(UTC)
        end = start + timedelta(days=1)
        now = datetime.now(UTC)
        partial = end > now
        if partial:
            end = now
        rows = (
            db.execute(
                select(IntelligenceItem)
                .where(
                    IntelligenceItem.collected_at >= start,
                    IntelligenceItem.collected_at < end,
                    IntelligenceItem.status == "published",
                )
                .order_by(IntelligenceItem.confidence.desc().nullslast(), IntelligenceItem.collected_at)
            )
            .scalars()
            .all()
        )
        # Every section keeps its own quota so one noisy source cannot crowd out the others.
        per_section: dict[str, int] = {}
        items: list[IntelligenceItem] = []
        for row in rows:
            quota = per_section.get(row.item_type, 0)
            if quota >= 24:
                continue
            per_section[row.item_type] = quota + 1
            items.append(row)
        report = db.execute(select(DailyReport).where(DailyReport.report_date == report_date)).scalar_one_or_none()
        if report is None:
            report = DailyReport(
                report_date=report_date,
                title=f"{report_date.month}月{report_date.day}日 · 技术日报",
                title_en=f"{report_date.strftime('%B')} {report_date.day} · Daily briefing",
                status="draft",
            )
            db.add(report)
            db.flush()
        window_text = (
            f"{report_date.isoformat()} 00:00 至当前（当日尚未结束）"
            if partial
            else f"{report_date.isoformat()} 00:00 至次日 00:00"
        )
        # Prefer a written intro over the template; the template stays as the
        # fallback when the LLM is unconfigured or out of budget.
        generated_intro = None
        if items:
            from app.services.deep_analysis import generate_daily_intro

            generated_intro = generate_daily_intro(
                [
                    {
                        "title": i.title,
                        "summary": i.summary,
                        "type": i.item_type,
                        "category": i.category,
                    }
                    for i in items
                ]
            )
        report.intro = (
            generated_intro["intro"]
            if generated_intro
            else (
                f"本日报覆盖北京时间 {window_text} 的采集结果，"
                "所有条目均标注来源与采集时间，AI 整理内容需人工审核后才会公开。"
            )
        )
        # English twin, built from the same window rather than translated, so the
        # English page never shows a Chinese intro under an English heading.
        report.intro_en = (
            f"This briefing covers collection between {window_text} (Asia/Shanghai). "
            "Every item states its source and collection time; AI-drafted content is "
            "published only after human review."
        )
        report.stats = {
            "partial": partial,
            "items": len(items),
            "projects": sum(1 for i in items if i.item_type == "project"),
            "discussions": sum(1 for i in items if i.item_type == "discussion"),
            "papers": sum(1 for i in items if i.item_type == "paper"),
            "window_start": start.isoformat(),
            "window_end": end.isoformat(),
        }
        report.highlights = [
            {
                "slug": i.slug,
                "title": i.title,
                "title_en": i.title_en,
                "summary": i.summary[:120],
                "summary_en": (i.summary_en or "")[:120],
                "category": i.category,
            }
            for i in items[:5]
        ]
        db.query(DailyReportItem).filter(DailyReportItem.report_id == report.id).delete()
        for index, item in enumerate(items):
            db.add(
                DailyReportItem(
                    report_id=report.id,
                    item_type=item.item_type,
                    item_id=item.id,
                    section_key=item.item_type,
                    sort_order=index,
                )
            )
        db.commit()
        return {"report_date": report_date.isoformat(), "items": len(items), "status": report.status}
    finally:
        db.close()


def publish_due_reports() -> int:
    """Publish draft reports whose content was approved; keeps AI output off the public site until then."""
    db: Session = SessionLocal()
    try:
        rows = db.execute(select(DailyReport).where(DailyReport.status == "approved")).scalars().all()
        for report in rows:
            report.status = "published"
            report.published_at = datetime.now(UTC)
        db.commit()
        return len(rows)
    finally:
        db.close()


def seed_demo_status() -> None:
    """No-op placeholder kept out of the public path: real data only."""
    return None
