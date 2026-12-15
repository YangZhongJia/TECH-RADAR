from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import select

from app.api.admin import ensure_admin_user
from app.core.logging import configure_logging
from app.db.models import Category, DataSource, IntelligenceItem, Project, ProjectSnapshot
from app.db.session import SessionLocal
from app.services.jobs import SOURCE_META, build_daily_report, run_all_collections, run_collection
from app.services.ranking import compute_rankings
from app.services.testing_taxonomy import CATEGORY_NAMES, VERDICTS

CATEGORY_SEED = [
    ("ai", "AI", "Artificial Intelligence", "AI 工具与平台", "cpu", 1),
    ("ai_agent", "AI Agent", "AI Agents", "编码、浏览器、桌面与多智能体框架", "bot", 2),
    ("llm", "大模型", "Large Language Models", "模型、推理与训练框架", "brain", 3),
    ("developer_tools", "开发工具", "Developer Tools", "CLI、IDE、SDK 与框架", "terminal", 4),
    ("testing", "软件测试", "Testing", "UI 自动化、接口、性能与安全测试", "flask", 5),
    ("product_design", "产品设计", "Product & Design", "设计系统与原型工具", "pen", 6),
    ("documentation", "技术文档", "Documentation", "文档站、知识库与规范", "book", 7),
    ("security", "安全", "Security", "漏洞、供应链与红队工具", "shield", 8),
    ("infrastructure", "基础设施", "Infrastructure", "云原生、数据库与可观测性", "server", 9),
    ("research", "研究论文", "Research", "论文与前沿研究", "microscope", 10),
]


def seed_categories() -> int:
    db = SessionLocal()
    try:
        created = 0
        for key, name_zh, name_en, description, icon, order in CATEGORY_SEED:
            if db.execute(select(Category).where(Category.key == key)).scalar_one_or_none() is None:
                db.add(
                    Category(
                        key=key,
                        name_zh=name_zh,
                        name_en=name_en,
                        description=description,
                        icon=icon,
                        sort_order=order,
                    )
                )
                created += 1
        db.commit()
        return created
    finally:
        db.close()


def seed_sources() -> int:
    db = SessionLocal()
    try:
        created = 0
        for key, (name, base_url) in SOURCE_META.items():
            if db.execute(select(DataSource).where(DataSource.key == key)).scalar_one_or_none() is None:
                db.add(DataSource(key=key, name=name, base_url=base_url, source_type="api"))
                created += 1
        db.commit()
        return created
    finally:
        db.close()


def backfill_snapshots(days: int = 30) -> int:
    """Snapshot history must come from real observations. We never fabricate a curve:
    this only records the *current* values once, so the chart shows what we actually saw."""
    db = SessionLocal()
    try:
        now = datetime.now().astimezone().replace(minute=0, second=0, microsecond=0)
        count = 0
        for project in db.execute(select(Project)).scalars().all():
            existing = db.execute(
                select(ProjectSnapshot).where(
                    ProjectSnapshot.project_id == project.id, ProjectSnapshot.observed_at == now
                )
            ).scalar_one_or_none()
            if existing is None:
                db.add(
                    ProjectSnapshot(
                        project_id=project.id,
                        observed_at=now,
                        stars=project.stars,
                        forks=project.forks,
                        open_issues=project.open_issues,
                        pushed_at=project.pushed_at,
                    )
                )
                count += 1
        db.commit()
        return count
    finally:
        db.close()


def write_sitemap(output: str) -> dict:
    """Sitemap built from published entities only, so crawlers never see drafts."""
    # .env supplies PUBLIC_BASE_URL in Docker; fall back to the settings value so
    # the CLI works the same whether it reads os.environ or pydantic-settings.
    from app.core.config import settings
    from app.db.models import Agent, AIModel, Project

    base = (os.environ.get("PUBLIC_BASE_URL") or settings.public_base_url).rstrip("/")
    db = SessionLocal()
    try:
        entries: list[tuple[str, str | None]] = [
            ("/", None),
            ("/daily", None),
            ("/projects", None),
            ("/rankings", None),
            ("/topics", None),
            ("/compare", None),
            ("/methodology", None),
            ("/agents", None),
            ("/models", None),
            ("/about", None),
        ]
        from app.services.normalization import SITE_TOPICS

        entries.extend((f"/topics/{key}", None) for key, _name, _desc, _kw in SITE_TOPICS)
        for project in db.execute(select(Project).where(Project.content_status == "published")).scalars():
            entries.append((f"/projects/{project.slug}", project.last_seen_at.isoformat()[:10]))
        for agent in db.execute(select(Agent).where(Agent.status == "published")).scalars():
            entries.append((f"/agents/{agent.slug}", agent.last_seen_at.isoformat()[:10]))
        for model in db.execute(select(AIModel).where(AIModel.content_status == "published")).scalars():
            entries.append((f"/models/{model.slug}", model.last_seen_at.isoformat()[:10]))
        for item in db.execute(
            select(IntelligenceItem).where(IntelligenceItem.status == "published")
        ).scalars():
            stamp = (item.published_at or item.collected_at).isoformat()[:10]
            entries.append((f"/intelligence/{item.slug}", stamp))
            if item.entity_type == "project":
                project = db.get(Project, item.entity_id) if item.entity_id else None
                if project is not None:
                    entries.append((f"/projects/{project.slug}", stamp))
        urls = "\n".join(
            f"  <url><loc>{base}{path}</loc>{f'<lastmod>{stamp}</lastmod>' if stamp else ''}</url>"
            for path, stamp in entries
        )
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            f"{urls}\n</urlset>\n"
        )
        Path(output).write_text(xml, encoding="utf-8")
        return {"file": output, "urls": len(entries)}
    finally:
        db.close()



def backfill_model_copy() -> int:
    """Rewrite every model blurb in both languages from its stored fields.

    No network and no LLM: the task, context window, counts and licence are all
    already columns, so the nightly job can refresh this for free.
    """
    from app.db.models import AIModel
    from app.services.normalization import model_description

    db = SessionLocal()
    written = 0
    try:
        for model in db.execute(select(AIModel)).scalars().all():
            fields = dict(
                display_name=model.display_name,
                provider=model.provider,
                category=model.category,
                context_window=model.context_window,
                downloads=model.downloads,
                likes=model.likes,
                license_name=model.license_name,
                observation_score=float(model.observation_score)
                if model.observation_score is not None
                else None,
            )
            model.description_zh = model_description(language="zh", **fields)
            model.description_en = model_description(language="en", **fields)
            written += 1
        db.commit()
    finally:
        db.close()
    return written


def enrich_descriptions(limit: int = 0, force: bool = False) -> dict:
    """Rewrite project summaries so each one states what the project does.

    With an LLM configured this produces a real Chinese functional summary; with
    none it falls back to translating the source description. Projects whose
    summary is already Chinese are skipped unless `force`, so a rerun only pays
    for what is still missing.
    """
    from app.db.models import Agent, Project
    from app.services.normalization import chinese_description, english_description

    db = SessionLocal()
    updated = 0
    skipped = 0
    try:
        stmt = select(Project).order_by(Project.stars.desc().nullslast())
        if limit:
            stmt = stmt.limit(limit)
        projects = db.execute(stmt).scalars().all()

        # Each summary is one independent HTTP call, so the work runs on a small
        # thread pool: serially, 240 rows took over two minutes and the CLI
        # looked hung. The translation cache is shared, so parallelism only
        # multiplies distinct texts, not total calls.
        from concurrent.futures import ThreadPoolExecutor

        pending = []
        for project in projects:
            current = project.one_liner_zh or ""
            has_cjk = any("\u4e00" <= ch <= "\u9fff" for ch in current)
            if has_cjk and not force:
                skipped += 1
                continue
            pending.append((project, current))

        def describe(project):
            # A session is not thread-safe, so each worker opens its own. This
            # keeps the translation cache working, which is the whole point of
            # not paying for the same sentence twice.
            from app.db.session import SessionLocal as _Session

            worker_db = _Session()
            try:
                kwargs = dict(
                    name=project.name,
                    owner=project.owner,
                    category_key=project.category_key,
                    topics=project.site_topics or [],
                    language=project.primary_language,
                    license_spdx=project.license_spdx,
                    stars=project.stars,
                    description=project.description_original,
                    db=worker_db,
                )
                text = chinese_description(**kwargs)[:200]
                english = english_description(**kwargs)[:200]
                worker_db.commit()
                return text, english
            finally:
                worker_db.close()

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(describe, [p for p, _ in pending]))
        for (project, current), (new, english) in zip(pending, results, strict=True):
            if new != current:
                project.one_liner_zh = new
                project.one_liner_en = english
                updated += 1
        db.commit()

        # Agents mirror their project summary.
        agents = 0
        for agent in db.execute(select(Agent)).scalars().all():
            project = db.execute(select(Project).where(Project.slug == agent.slug)).scalar_one_or_none()
            if project and agent.one_liner_zh != project.one_liner_zh:
                agent.one_liner_zh = project.one_liner_zh
                agent.description_zh = project.description_zh or project.one_liner_zh
                agent.one_liner_en = project.one_liner_en
                agent.description_en = project.description_en or project.one_liner_en
                agents += 1
        db.commit()
        return {"updated": updated, "skipped": skipped, "agents": agents, "llm": _llm_on()}
    finally:
        db.close()


def _llm_on() -> bool:
    from app.services.ai import llm_available

    return llm_available()


TOOL_SEED_FIELDS = (
    "name",
    "vendor",
    "website_url",
    "repo_url",
    "logo_url",
    "category_key",
    "summary_zh",
    "summary_en",
    "description_md_zh",
    "description_md_en",
    "pricing_model",
    "price_note",
    "deployment",
    "features",
    "pros",
    "cons",
    "best_for",
    "not_for",
    "editor_score",
    "verdict",
    "tested_at",
    "last_verified_at",
    "featured_rank",
    "sponsor_label",
    "seo_title",
    "seo_description",
)

REVIEW_SEED_FIELDS = (
    "title",
    "dek",
    "body_md",
    "body_md_en",
    "verdict",
    "tested_at",
    "test_env",
    "author",
    "cover_image_url",
    "seo_title",
    "seo_description",
)


def _seed_path(file: str) -> Path:
    """Resolve a seed file from cwd, then by walking up from this module.

    The documented invocation runs inside `apps/api`, while the file lives in
    the root `docs/` tree. Walking every parent also covers images where this
    module sits directly under the root, which made parents[3] raise IndexError.
    """
    path = Path(file)
    if path.is_absolute() or path.exists():
        return path
    for parent in Path(__file__).resolve().parents:
        candidate = parent / path
        if candidate.exists():
            return candidate
    return path


def _seed_date(value):
    if isinstance(value, str) and value:
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None
    return value


def _seed_datetime(value):
    if isinstance(value, str) and value:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return value


def seed_testing(file: str) -> dict:
    """Upsert tools and reviews from JSON as drafts. Never publishes.

    Seed content is placeholder by design: the operator verifies each row, fills
    the editorial fields and publishes from the admin panel.
    """
    from app.db.models import TestingReview, TestingTool

    path = _seed_path(file)
    if not path.exists():
        raise FileNotFoundError(f"seed file not found: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    tools = payload.get("tools") or []
    reviews = payload.get("reviews") or []
    skipped: list[str] = []
    created_tools = updated_tools = created_reviews = updated_reviews = 0
    db = SessionLocal()
    try:
        for entry in tools:
            slug = (entry.get("slug") or "").strip()
            if not slug or entry.get("category_key") not in CATEGORY_NAMES:
                skipped.append(f"tool:{slug or '?'}")
                continue
            data = {key: entry[key] for key in TOOL_SEED_FIELDS if key in entry}
            for field in ("tested_at", "last_verified_at"):
                if field in data:
                    data[field] = _seed_date(data[field])
            row = db.execute(select(TestingTool).where(TestingTool.slug == slug)).scalar_one_or_none()
            if row is None:
                db.add(TestingTool(slug=slug, status="draft", **data))
                created_tools += 1
            else:
                for key, value in data.items():
                    setattr(row, key, value)
                row.status = "draft"
                updated_tools += 1
        db.flush()

        tool_ids = {
            row.slug: row.id
            for row in db.execute(select(TestingTool)).scalars().all()
        }
        for entry in reviews:
            slug = (entry.get("slug") or "").strip()
            tool_slug = entry.get("tool_slug")
            raw_tool_id = entry.get("tool_id")
            if raw_tool_id:
                from uuid import UUID

                try:
                    raw_tool_id = UUID(str(raw_tool_id))
                except ValueError:
                    raw_tool_id = None
            tool_id = tool_ids.get(tool_slug) if tool_slug else raw_tool_id
            verdict = entry.get("verdict", "reference")
            if not slug or not entry.get("title") or (tool_slug and tool_id is None) or verdict not in VERDICTS:
                skipped.append(f"review:{slug or '?'}")
                continue
            data = {key: entry[key] for key in REVIEW_SEED_FIELDS if key in entry}
            if "tested_at" in data:
                data["tested_at"] = _seed_date(data["tested_at"])
            row = db.execute(select(TestingReview).where(TestingReview.slug == slug)).scalar_one_or_none()
            if row is None:
                db.add(TestingReview(slug=slug, tool_id=tool_id, status="draft", **data))
                created_reviews += 1
            else:
                for key, value in data.items():
                    setattr(row, key, value)
                row.tool_id = tool_id
                row.status = "draft"
                updated_reviews += 1
        db.commit()
    finally:
        db.close()
    return {
        "tools_created": created_tools,
        "tools_updated": updated_tools,
        "reviews_created": created_reviews,
        "reviews_updated": updated_reviews,
        "skipped": skipped,
    }


def import_testing(file: str) -> dict:
    """Upsert the published testing channel from a JSON fixture.

    The chat seed only carries skeleton rows, so a fresh deploy had an empty
    /testing until someone filled 30 tools by hand. This importer restores the
    reviewed content and keeps each row hidden: status is left as a draft so the
    editorial gate still applies, unless the fixture row passes publish checks.
    """
    from app.db.models import TestingReview, TestingTool
    from app.services.testing import review_publish_problems, tool_publish_problems

    path = _seed_path(file)
    if not path.exists():
        raise FileNotFoundError(f"seed file not found: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    tools = payload.get("tools") or []
    reviews = payload.get("reviews") or []
    skipped: list[str] = []
    created_tools = updated_tools = created_reviews = updated_reviews = 0
    db = SessionLocal()
    try:
        for entry in tools:
            slug = (entry.get("slug") or "").strip()
            if not slug or entry.get("category_key") not in CATEGORY_NAMES:
                skipped.append(f"tool:{slug or '?'}")
                continue
            data = {key: entry[key] for key in TOOL_SEED_FIELDS if key in entry}
            for field in ("tested_at", "last_verified_at"):
                if data.get(field):
                    data[field] = _seed_date(data[field])
            row = db.execute(select(TestingTool).where(TestingTool.slug == slug)).scalar_one_or_none()
            if row is None:
                row = TestingTool(slug=slug, **data)
                db.add(row)
                created_tools += 1
            else:
                for key, value in data.items():
                    setattr(row, key, value)
                updated_tools += 1
            row.status = "draft"
            if entry.get("status") == "published":
                problems = tool_publish_problems(row)
                if problems:
                    skipped.append(f"tool:{slug}:{problems[0]}")
                else:
                    row.status = "published"
        db.flush()

        tool_ids = {row.slug: row.id for row in db.execute(select(TestingTool)).scalars().all()}
        for entry in reviews:
            slug = (entry.get("slug") or "").strip()
            tool_slug = entry.get("tool_slug")
            if not slug or not entry.get("title") or (tool_slug and tool_slug not in tool_ids):
                skipped.append(f"review:{slug or '?'}")
                continue
            data = {key: entry[key] for key in REVIEW_SEED_FIELDS if key in entry}
            if data.get("tested_at"):
                data["tested_at"] = _seed_date(data["tested_at"])
            row = db.execute(select(TestingReview).where(TestingReview.slug == slug)).scalar_one_or_none()
            if row is None:
                row = TestingReview(slug=slug, status="draft", **data)
                db.add(row)
                created_reviews += 1
            else:
                for key, value in data.items():
                    setattr(row, key, value)
                updated_reviews += 1
            row.tool_id = tool_ids.get(tool_slug)
            row.status = "draft"
            if entry.get("status") == "published":
                problems = review_publish_problems(row)
                if problems:
                    skipped.append(f"review:{slug}:{problems[0]}")
                else:
                    row.status = "published"
                    if row.published_at is None:
                        row.published_at = _seed_datetime(entry.get("published_at"))
        db.commit()
    finally:
        db.close()
    return {
        "tools_created": created_tools,
        "tools_updated": updated_tools,
        "reviews_created": created_reviews,
        "reviews_updated": updated_reviews,
        "skipped": skipped,
    }


def main(argv: list[str] | None = None) -> int:
    configure_logging()
    parser = argparse.ArgumentParser(prog="techradar")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db", help="create tables and seed reference data")
    sub.add_parser("create-admin", help="bootstrap admin from env")
    collect = sub.add_parser("collect", help="run collectors")
    collect.add_argument("--source", choices=[*SOURCE_META, "all"], default="all")
    rank = sub.add_parser("rank", help="recompute rankings")
    rank.add_argument("--print", action="store_true")
    report = sub.add_parser("build-report", help="build daily digest draft")
    report.add_argument("--date", type=str, default=None)
    pub = sub.add_parser("publish-report", help="publish a draft report by date")
    pub.add_argument("--date", type=str, required=True)
    sub.add_parser("backfill", help="record a snapshot for every project")
    deep = sub.add_parser("deep-analysis", help="generate long-form LLM analysis from each project's README")
    deep.add_argument("--limit", type=int, default=0, help="0 = every project still missing a row")
    deep.add_argument("--all", action="store_true", help="also regenerate projects that already have a row")
    deep.add_argument("--workers", type=int, default=6, help="parallel README+LLM calls")
    deep.add_argument(
        "--stale-model",
        action="store_true",
        help="regenerate only rows written by a different model than the configured one",
    )
    bav = sub.add_parser("backfill-owner-avatars", help="fill owner_avatar_url from the GitHub search API")
    bav.add_argument("--limit", type=int, default=80)
    intel = sub.add_parser("polish-intel", help="rewrite intelligence headlines/summaries in zh + en (LLM)")
    intel.add_argument("--limit", type=int, default=0, help="0 = every queued item")
    intel.add_argument("--concurrency", type=int, default=6)
    intel.add_argument("--stale", action="store_true", help="only rows that never got an English summary")
    polish = sub.add_parser("polish-copy", help="rewrite project blurbs so they read at a glance (LLM)")
    polish.add_argument("--limit", type=int, default=60, help="how many projects this run")
    polish.add_argument("--force", action="store_true", help="redo rows already marked as polished")
    enrich = sub.add_parser("enrich", help="regenerate Chinese descriptions, using the LLM when configured")
    enrich.add_argument("--limit", type=int, default=0, help="0 = all projects")
    enrich.add_argument("--force", action="store_true", help="also rewrite summaries that are already Chinese")
    approve = sub.add_parser("approve", help="operator review action: approve queued drafts")
    approve.add_argument("--limit", type=int, default=100)
    approve.add_argument("--reason", type=str, default="operator review")
    sub.add_parser(
        "backfill-model-copy",
        help="regenerate model blurbs in both languages from stored fields (no LLM)",
    )
    sub.add_parser("bootstrap", help="init-db + seed + collect all + rank + report")
    sitemap = sub.add_parser("sitemap", help="write sitemap.xml for published entities")
    sitemap.add_argument("--output", default="../web/public/sitemap.xml")
    seed_testing_cmd = sub.add_parser("seed-testing", help="upsert testing tools and reviews as drafts")
    seed_testing_cmd.add_argument("--file", default="docs/seed/testing_tools.json")
    import_testing_cmd = sub.add_parser("import-testing", help="upsert published testing content from a JSON fixture")
    import_testing_cmd.add_argument("--file", default="docs/seed/testing_channel_published.json")

    args = parser.parse_args(argv)

    if args.command == "init-db":
        import subprocess

        from app.db.session import Base, engine

        # Schema comes from Alembic; create_all() only fills in a fresh dev database when no
        # migration has been applied yet, and is never used for production changes.
        try:
            result = subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", "head"],
                check=False,
                capture_output=True,
                text=True,
            )
            if result.returncode != 0:
                raise RuntimeError(result.stderr.strip()[-400:])
        except (RuntimeError, FileNotFoundError) as exc:
            print(json.dumps({"warning": f"alembic failed ({exc}); falling back to create_all"}, ensure_ascii=False))
            Base.metadata.create_all(engine)
        print(json.dumps({"categories": seed_categories(), "sources": seed_sources()}, ensure_ascii=False))
        return 0
    if args.command == "create-admin":
        db = SessionLocal()
        try:
            ensure_admin_user(db)
            print(json.dumps({"ok": True}))
        finally:
            db.close()
        return 0
    if args.command == "collect":
        if args.source == "all":
            print(json.dumps(run_all_collections("manual"), ensure_ascii=False, indent=2))
        else:
            result = run_collection(args.source, "manual")
            if args.source == "swebench":
                from app.services.ingestion.pipeline import refresh_benchmark_ranks

                db = SessionLocal()
                try:
                    refresh_benchmark_ranks(db)
                finally:
                    db.close()
            print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if args.command == "rank":
        db = SessionLocal()
        try:
            print(json.dumps(compute_rankings(db), ensure_ascii=False))
        finally:
            db.close()
        return 0
    if args.command == "build-report":
        report_date = date.fromisoformat(args.date) if args.date else None
        print(json.dumps(build_daily_report(report_date), ensure_ascii=False))
        return 0
    if args.command == "publish-report":
        from app.db.models import DailyReport

        db = SessionLocal()
        try:
            target = db.execute(
                select(DailyReport).where(DailyReport.report_date == date.fromisoformat(args.date))
            ).scalar_one_or_none()
            if target is None:
                print(json.dumps({"error": "report not found"}, ensure_ascii=False))
                return 1
            target.status = "published"
            target.published_at = datetime.now().astimezone()
            db.commit()
            print(json.dumps({"published": args.date}, ensure_ascii=False))
        finally:
            db.close()
        return 0
    if args.command == "approve":
        from app.db.models import AdminUser, IntelligenceItem, Project, ProjectAnalysis, ReviewAction

        db = SessionLocal()
        try:
            operator = db.execute(select(AdminUser).order_by(AdminUser.created_at)).scalars().first()
            rows = (
                db.execute(
                    select(IntelligenceItem)
                    .where(IntelligenceItem.status.in_(("in_review", "draft", "enriched", "discovered")))
                    .order_by(IntelligenceItem.created_at)
                    .limit(args.limit)
                )
                .scalars()
                .all()
            )
            now = datetime.now().astimezone()
            for item in rows:
                item.status = "published"
                item.published_at = now
                if operator is not None:
                    item.reviewed_by = operator.id
                if item.entity_type == "project" and item.entity_id:
                    project = db.get(Project, item.entity_id)
                    analysis = db.execute(
                        select(ProjectAnalysis)
                        .where(ProjectAnalysis.project_id == item.entity_id)
                        .order_by(ProjectAnalysis.created_at.desc())
                        .limit(1)
                    ).scalar_one_or_none()
                    if project is not None and analysis is not None:
                        from app.services.normalization import sync_project_copy

                        sync_project_copy(project, analysis, db)
                db.add(
                    ReviewAction(
                        admin_user_id=operator.id if operator else None,
                        target_type="intelligence",
                        target_id=item.id,
                        action="approve",
                        reason=args.reason,
                        before_data={"status": "in_review"},
                        after_data={"status": "published"},
                    )
                )
            db.commit()
            print(json.dumps({"approved": len(rows)}, ensure_ascii=False))
        finally:
            db.close()
        return 0
    if args.command == "deep-analysis":
        from app.services.deep_analysis import run_batch

        print(
            json.dumps(
                run_batch(
                    args.limit,
                    only_missing=not args.all,
                    workers=args.workers,
                    stale_model_only=args.stale_model,
                ),
                ensure_ascii=False,
            )
        )
        return 0
    if args.command == "backfill-model-copy":
        print(json.dumps({"models": backfill_model_copy()}, ensure_ascii=False))
        return 0
    if args.command == "enrich":
        print(json.dumps(enrich_descriptions(args.limit, args.force), ensure_ascii=False))
        return 0
    if args.command == "backfill":
        print(json.dumps({"snapshots": backfill_snapshots()}, ensure_ascii=False))
        return 0
    if args.command == "sitemap":
        print(json.dumps(write_sitemap(args.output), ensure_ascii=False))
        return 0
    if args.command == "seed-testing":
        print(json.dumps(seed_testing(args.file), ensure_ascii=False))
        return 0
    if args.command == "import-testing":
        print(json.dumps(import_testing(args.file), ensure_ascii=False))
        return 0
    if args.command == "backfill-owner-avatars":
        import time

        import httpx

        from app.db.models import Project as ProjectModel

        db = SessionLocal()
        try:
            rows = (
                db.execute(
                    select(ProjectModel)
                    .where(ProjectModel.owner_avatar_url.is_(None))
                    .order_by(ProjectModel.stars.desc().nullslast())
                    .limit(args.limit)
                )
                .scalars()
                .all()
            )
            filled = 0
            # Search allows 10 requests a minute unauthenticated; the repo
            # qualifier returns exactly one item, owner included.
            for row in rows:
                try:
                    response = httpx.get(
                        "https://api.github.com/search/repositories",
                        params={"q": f"repo:{row.full_name}"},
                        headers={
                            "User-Agent": "TechRadarBot/0.3.1",
                            "Accept": "application/vnd.github+json",
                        },
                        timeout=20.0,
                    )
                    if response.status_code == 200:
                        items = response.json().get("items") or []
                        if items:
                            url = ((items[0].get("owner") or {}).get("avatar_url")) or None
                            if url:
                                row.owner_avatar_url = url
                                filled += 1
                except httpx.HTTPError:
                    pass
                time.sleep(6.5)
            db.commit()
        finally:
            db.close()
        print(json.dumps({"checked": len(rows), "filled": filled}, ensure_ascii=False))
        return 0
    if args.command == "polish-intel":
        from app.services.intel_copy import polish_intel

        print(json.dumps(polish_intel(limit=args.limit, concurrency=args.concurrency, stale_only=args.stale), ensure_ascii=False))
        return 0
    if args.command == "polish-copy":
        from app.services.copy_polish import polish_projects

        db = SessionLocal()
        try:
            result = polish_projects(db, limit=args.limit, force=args.force)
        finally:
            db.close()
        print(json.dumps(result, ensure_ascii=False))
        return 0
    if args.command == "bootstrap":
        from app.db.session import Base, engine

        Base.metadata.create_all(engine)
        seed_categories()
        seed_sources()
        db = SessionLocal()
        try:
            ensure_admin_user(db)
        finally:
            db.close()
        results = run_all_collections("bootstrap")
        print(json.dumps(results, ensure_ascii=False, indent=2))
        db = SessionLocal()
        try:
            print(json.dumps(compute_rankings(db), ensure_ascii=False))
        finally:
            db.close()
        print(json.dumps(build_daily_report(), ensure_ascii=False))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())

