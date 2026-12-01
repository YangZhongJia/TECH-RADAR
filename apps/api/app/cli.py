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
    approve = sub.add_parser("approve", help="operator review action: approve queued drafts")
    approve.add_argument("--limit", type=int, default=100)
    approve.add_argument("--reason", type=str, default="operator review")
    sub.add_parser("bootstrap", help="init-db + seed + collect all + rank + report")
    sitemap = sub.add_parser("sitemap", help="write sitemap.xml for published entities")
    sitemap.add_argument("--output", default="../web/public/sitemap.xml")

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
                        project.description_zh = analysis.summary
                        project.one_liner_zh = analysis.one_liner or (project.description_original or "")[:140]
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
    if args.command == "backfill":
        print(json.dumps({"snapshots": backfill_snapshots()}, ensure_ascii=False))
        return 0
    if args.command == "sitemap":
        print(json.dumps(write_sitemap(args.output), ensure_ascii=False))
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
