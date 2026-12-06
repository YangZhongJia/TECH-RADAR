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
    AIModel,
    DailyReport,
    DailyReportItem,
    IntelligenceItem,
    Project,
    ReviewAction,
)
from app.db.session import SessionLocal
from app.services.ingestion.benchmarks import SWEBenchAdapter
from app.services.ingestion.feeds import AINewsAdapter, ArxivAdapter, HackerNewsAdapter, HuggingFaceAdapter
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
    "ai_news": ("AI 科技媒体", "https://techcrunch.com/category/artificial-intelligence/"),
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
    if key == "ai_news":
        return AINewsAdapter()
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
        # The 23:55 run is meant to close the day, but five minutes short of
        # midnight it still counts as "not finished" and every report went out
        # labelled 当日尚未结束. Treat the last stretch as complete once
        # nothing else is scheduled to land: the remaining collections are the
        # 30-minute Hacker News poll and the 3-hourly GitHub sweep, so an hour
        # is a safe margin that still flags a genuine mid-day build.
        partial = end - now > timedelta(hours=1)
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
                f"本日报覆盖北京时间 {window_text} 的采集结果。"
                "条目按来源可信度自动审核后发布，来源与采集时间逐条标注，编辑可随时复核与下架。"
            )
        )
        # English twin, built from the same window rather than translated, so the
        # English page never shows a Chinese intro under an English heading.
        report.intro_en = (
            f"This briefing covers collection between {window_text} (Asia/Shanghai). "
            "Items are approved automatically by source confidence, each states its "
            "source and collection time, and editors can review or withdraw any of them."
        )
        report.stats = {
            "partial": partial,
            "items": len(items),
            "projects": sum(1 for i in items if i.item_type == "project"),
            "discussions": sum(1 for i in items if i.item_type == "discussion"),
            "papers": sum(1 for i in items if i.item_type == "paper"),
            "news": sum(1 for i in items if i.item_type == "ai_news"),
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


# Auto-review thresholds. Deliberately narrow: the point is to keep the site
# current without an operator on duty, not to empty the queue. Anything below
# these bars stays for a human, which is where the genuinely doubtful items live.
AUTO_MIN_CONFIDENCE = 0.75
# A project needs real traction to be worth the front page on its own.
AUTO_MIN_STARS = 2000
# Per section per run, so one noisy source cannot fill the whole day. Twelve
# made the daily page look thin on days when a source actually delivered; the
# report reads better with a fuller list and the confidence bar still does the
# filtering, so the cap only needs to stop one source from monopolising.
AUTO_PER_SECTION = 24


def auto_publish() -> dict:
    """Approve the strongest pending items so the site stays current unattended.

    Selection is by evidence, not by recency: confidence first (the collector
    scored it), then the project's stars or the discussion's heat. The operator
    keeps the veto — everything below the bar waits in the queue — and every
    automatic approval writes a ReviewAction so the decision is auditable after
    the fact rather than appearing from nowhere.
    """
    db: Session = SessionLocal()
    try:
        pending = (
            db.execute(
                select(IntelligenceItem)
                .where(IntelligenceItem.status == "in_review")
                .order_by(
                    IntelligenceItem.confidence.desc().nullslast(),
                    IntelligenceItem.collected_at.desc(),
                )
            )
            .scalars()
            .all()
        )
        if not pending:
            return {"published": 0, "skipped": 0, "reason": "queue empty"}

        # Stars for every project in one query; per-row lookups would be N+1.
        project_ids = [i.entity_id for i in pending if i.entity_type == "project" and i.entity_id]
        stars: dict[Any, int] = {}
        if project_ids:
            for pid, value in db.execute(
                select(Project.id, Project.stars).where(Project.id.in_(project_ids))
            ).all():
                stars[pid] = int(value or 0)

        per_section: dict[str, int] = {}
        approved = 0
        skipped = 0
        now = datetime.now(UTC)
        for item in pending:
            confidence = float(item.confidence or 0)
            if confidence < AUTO_MIN_CONFIDENCE:
                skipped += 1
                continue
            # A project also has to be worth reading about.
            if item.item_type == "project":
                if stars.get(item.entity_id, 0) < AUTO_MIN_STARS:
                    skipped += 1
                    continue
            if per_section.get(item.item_type, 0) >= AUTO_PER_SECTION:
                skipped += 1
                continue

            before = {"status": item.status}
            item.status = "published"
            item.published_at = now
            item.reject_reason = None
            per_section[item.item_type] = per_section.get(item.item_type, 0) + 1
            approved += 1
            db.add(
                ReviewAction(
                    admin_user_id=None,
                    target_type="intelligence",
                    target_id=item.id,
                    action="auto_approve",
                    reason=(
                        f"自动发布：可信度 {confidence:.2f}，"
                        f"{'Star ' + str(stars.get(item.entity_id, 0)) if item.item_type == 'project' else item.item_type}"
                    ),
                    before_data=before,
                    after_data={"status": "published"},
                )
            )
        db.commit()

        # Deliberately no report publishing here. This runs every hour, and a
        # draft an operator just built must not go live on its own; the
        # scheduled daily_report task publishes the one it builds.
        return {
            "published": approved,
            "skipped": skipped,
            "sections": per_section,
        }
    finally:
        db.close()


# Sections whose title carries a fixed Chinese prefix before the source text.
# The prefix must survive translation, so it is split off and re-attached.
_TITLE_PREFIXES = ("社区讨论：", "新论文：")


def backfill_news_translation(limit: int = 40) -> dict:
    """Translate published items whose Chinese fields are still English.

    Items collected before each branch learned to translate are sitting on the
    site with an English headline under a Chinese heading. Rewriting them is
    cheaper than re-collecting, and it is the only way those rows ever become
    readable — re-running the collector would dedupe them as already seen.

    Discussion and paper titles are prefixed with Chinese ("社区讨论：…"), so a
    whole-string English check passes them over. The prefix is stripped first,
    and the translated subject is put back under the same prefix.
    """
    from app.services.translate import to_chinese

    db: Session = SessionLocal()
    try:
        rows = (
            db.execute(
                select(IntelligenceItem)
                .where(IntelligenceItem.item_type.in_(("ai_news", "discussion", "paper")))
                .order_by(IntelligenceItem.collected_at.desc())
                .limit(limit)
            )
            .scalars()
            .all()
        )
        updated = 0
        for item in rows:
            prefix, subject = "", item.title or ""
            for candidate in _TITLE_PREFIXES:
                if subject.startswith(candidate):
                    prefix, subject = candidate, subject[len(candidate):]
                    break
            # Only touch rows that are still English; a translated one keeps its
            # copy rather than paying the model to reword itself.
            if subject and _looks_english(subject):
                translated = to_chinese(db, subject)
                if translated:
                    item.title = (prefix + translated)[:290]
                    updated += 1
            # A discussion summary quotes the headline it was built from, so
            # translating the title alone leaves the old English subject in the
            # body. A whole-string check cannot see it: the sentence around the
            # quote is Chinese, so the body never "looks English". The quoted
            # subject is what has to be checked, and rebuilt from the title.
            if item.item_type == "discussion" and subject and _quoted_subject_is_english(item.summary or ""):
                note = (item.summary or "").split("。", 1)
                tail = note[1].strip() if len(note) > 1 else ""
                item.summary = (
                    f"社区正在讨论「{subject}」。"
                    + (tail or "热度只反映关注度，不代表技术结论。")
                )
                updated += 1
            # Papers quote the original title the same way. The title was
            # translated, so swapping the quote is enough — the surrounding
            # sentence and its caveat are already Chinese.
            elif item.item_type == "paper" and subject and _quoted_subject_is_english(item.summary or ""):
                item.summary = _replace_quoted_subject(item.summary or "", subject)
                updated += 1
            elif item.summary and _looks_english(item.summary):
                translated = to_chinese(db, item.summary[:400])
                if translated:
                    item.summary = translated
                    updated += 1
        db.commit()
        return {"checked": len(rows), "fields_updated": updated}
    finally:
        db.close()


def _looks_english(text: str) -> bool:
    """True when the string has Latin words and almost no Chinese characters.

    A rough ratio is enough: the question is "did translation ever run here",
    not "is this English", and a false negative only skips one row.
    """
    if not text:
        return False
    cjk = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
    latin = sum(1 for ch in text if ch.isascii() and ch.isalpha())
    return cjk == 0 and latin > 12


def _replace_quoted_subject(text: str, subject: str) -> str:
    """Swap the quoted headline for `subject`, keeping the sentence around it."""
    start = text.find("「")
    end = text.find("」", start + 1)
    if start == -1 or end == -1:
        return text
    return text[: start + 1] + subject + text[end:]


def _quoted_subject_is_english(text: str) -> bool:
    """True when a discussion summary still quotes an English headline.

    The sentence is Chinese, so a whole-string check says "translated" while the
    quote in the middle is the untranslated headline the reader actually reads.
    """
    start = text.find("「")
    end = text.find("」", start + 1)
    if start == -1 or end == -1:
        return False
    return _looks_english(text[start + 1:end])


def warm_avatar_cache(limit: int = 200) -> dict:
    """Fetch avatars for published projects and models into the proxy cache.

    A visitor's browser asks for the avatar and gets initials if the fetch
    fails; the browser then keeps that answer for the session. Fetching ahead
    of the first visit means a slow or briefly unreachable CDN is an internal
    problem rather than something a reader sees. Failures are not cached, so a
    later run retries them.
    """
    from app.services import avatar_proxy
    from app.services.avatars import model_avatar, project_avatar

    db: Session = SessionLocal()
    try:
        projects = (
            db.execute(select(Project).where(Project.stars.isnot(None)).order_by(Project.stars.desc()).limit(limit))
            .scalars()
            .all()
        )
        wanted: list[str] = []
        for project in projects:
            # Prefer the API-reported avatar: the login path can return a blank
            # placeholder, and warming that would cache the blank.
            url = project_avatar(project.owner, project.owner_avatar_url)
            if url:
                wanted.append(url)
        for model in db.execute(select(AIModel).limit(limit)).scalars().all():
            url = model_avatar(model)
            if url:
                wanted.append(url)

        from concurrent.futures import ThreadPoolExecutor
        from urllib.parse import parse_qs, urlsplit

        upstreams: list[str] = []
        seen: set[str] = set()
        for proxied in wanted:
            # The proxy takes the upstream URL; strip our own wrapper.
            parts = urlsplit(proxied)
            if not parts.path.endswith("/avatar"):
                continue
            upstream = (parse_qs(parts.query).get("src") or [""])[0]
            if not upstream or upstream in seen:
                continue
            seen.add(upstream)
            upstreams.append(upstream)

        # Serial fetches took longer than the task's own timeout once the list
        # grew past a couple of hundred. Each one is network-bound, so a small
        # pool finishes the sweep in a fraction of the time without hammering
        # the API.
        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(avatar_proxy.fetch_cached, upstreams))
        fetched = sum(1 for r in results if r is not None)
        return {"checked": len(upstreams), "fetched": fetched, "failed": len(upstreams) - fetched}
    finally:
        db.close()


def publish_due_reports(report_date: date | None = None) -> int:
    """Publish reports that are ready for the public site.

    A report is ready when it was explicitly approved, or when its items were
    already gated by `auto_publish`. The second case is why the site stays
    current with no operator: the per-item confidence bar did the reviewing, so
    holding the report itself back would only delay content that already passed.

    `report_date` narrows this to one day, which is what the scheduled task
    uses. Without it a manual draft would go out on the next sweep, and the
    reports page promises a draft stays private until someone publishes it.
    """
    db: Session = SessionLocal()
    try:
        stmt = select(DailyReport).where(DailyReport.status.in_(("approved", "draft")))
        if report_date is not None:
            stmt = stmt.where(DailyReport.report_date == report_date)
        rows = db.execute(stmt).scalars().all()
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
