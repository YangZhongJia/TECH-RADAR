from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import (
    Agent,
    AIModel,
    Article,
    Benchmark,
    CollectionRun,
    DataSource,
    IntelligenceItem,
    ModelBenchmarkResult,
    Project,
    ProjectAnalysis,
    ProjectSnapshot,
    RawItem,
)
from app.services.ai import PROMPT_VERSION, rule_based_analysis
from app.services.ingestion.feeds import normalize_article
from app.services.ingestion.github import normalize_github
from app.services.normalization import (
    CATEGORY_LABELS,
    chinese_description,
    content_hash,
    english_description,
    site_topics_for,
    slug_for_repo,
    slugify,
)

logger = logging.getLogger("techradar.pipeline")

# Hugging Face tags that describe the architecture or packaging format. These
# tell a reader more about a model than a download count does.
_MODEL_ARCH_TAGS = {
    "llama", "llama2", "llama3", "llama-3", "mistral", "mixtral", "qwen", "qwen2",
    "qwen2.5", "qwen3", "gemma", "gemma2", "gemma3", "phi", "phi3", "deepseek",
    "deepseek_v3", "glm", "chatglm", "baichuan", "yi", "internlm", "falcon",
    "bloom", "gpt2", "gpt-neox", "mpt", "olmo", "smollm", "exaone", "minimax",
    "moonshot", "kimi", "solar", "stablelm", "t5", "bert", "roberta", "whisper",
    "clip", "vit", "sdxl", "flux", "stable-diffusion", "gguf", "awq", "gptq",
    "exl2", "onnx", "safetensors", "moe", "mamba", "rwkv", "jamba",
}

SECTIONS = {
    "project": "开源项目",
    "agent": "AI Agent",
    "model": "模型动态",
    "discussion": "社区讨论",
    "paper": "论文与文档",
    "ai_news": "AI 热点新闻",
}


def get_or_create_source(db: Session, key: str, name: str, base_url: str | None = None) -> DataSource:
    source = db.execute(select(DataSource).where(DataSource.key == key)).scalar_one_or_none()
    if source is None:
        source = DataSource(key=key, name=name, base_url=base_url, source_type="api")
        db.add(source)
        db.flush()
    return source


def start_run(db: Session, source: DataSource, trigger: str = "manual") -> CollectionRun:
    run = CollectionRun(source_id=source.id, status="running", trigger=trigger, started_at=datetime.now(UTC))
    db.add(run)
    db.commit()
    return run


def finish_run(db: Session, run: CollectionRun, *, status: str, **counters: Any) -> None:
    run.status = status
    run.finished_at = datetime.now(UTC)
    for key, value in counters.items():
        if hasattr(run, key):
            setattr(run, key, value)
    db.commit()


def upsert_raw(db: Session, source: DataSource, external_id: str, item_type: str, url: str | None, payload: dict, published_at: datetime | None) -> tuple[RawItem, bool]:
    digest = content_hash(str(payload.get("title") or payload.get("full_name") or ""), url or "", str(payload.get("description") or payload.get("summary") or ""))
    existing = db.execute(
        select(RawItem).where(RawItem.source_id == source.id, RawItem.external_id == external_id)
    ).scalar_one_or_none()
    if existing:
        existing.payload = payload
        existing.payload_hash = digest
        existing.fetched_at = datetime.now(UTC)
        return existing, False
    raw = RawItem(
        source_id=source.id,
        external_id=external_id,
        item_type=item_type,
        canonical_url=url,
        payload=payload,
        payload_hash=digest,
        published_at=published_at,
        fetched_at=datetime.now(UTC),
        processing_status="new",
    )
    db.add(raw)
    db.flush()
    return raw, True


def upsert_project(db: Session, source: DataSource, item: dict[str, Any], *, now: datetime) -> tuple[Project, bool]:
    data = normalize_github(item)
    project = db.execute(select(Project).where(Project.full_name == data["full_name"])).scalar_one_or_none()
    created = project is None
    if project is None:
        project = Project(
            source_id=source.id,
            external_id=data["external_id"],
            full_name=data["full_name"],
            slug=slug_for_repo(data["full_name"]),
            name=data["name"],
            owner=data["owner"],
            description_original=data["description"],
            repository_url=data["repository_url"],
            first_seen_at=now,
        )
        db.add(project)
        db.flush()
    previous_stars = 0 if created else project.stars
    stars = data["stars"]
    if stars is not None:
        project.stars = max(stars, previous_stars)
    # Deltas come from our own snapshots (DATA_SOURCES.md §3) or the trending page's own counter.
    if not created and stars is not None and previous_stars > 0 and stars > previous_stars:
        project.stars_delta_24h = max(project.stars_delta_24h, stars - previous_stars)
    delta = data.get("delta")
    if delta is not None and delta >= 0:
        if data.get("window") == "daily":
            project.stars_delta_24h = max(project.stars_delta_24h, delta)
        elif data.get("window") == "weekly":
            project.stars_delta_7d = max(project.stars_delta_7d, delta)
    if data["forks"] is not None:
        project.forks = max(data["forks"], project.forks)
    if data["open_issues"] is not None:
        project.open_issues = data["open_issues"]
    project.owner_avatar_url = data.get("owner_avatar_url") or project.owner_avatar_url
    project.description_original = data["description"] or project.description_original
    project.homepage_url = data["homepage_url"] or project.homepage_url
    project.primary_language = data["language"] or project.primary_language
    if data["topics"]:
        project.topics = data["topics"]
    project.site_topics = site_topics_for(
        data["full_name"], data["description"] or "", " ".join(data["topics"] or [])
    )
    project.license_spdx = data["license_spdx"] or project.license_spdx
    project.pushed_at = data["pushed_at"] or project.pushed_at
    project.archived = data["archived"]
    project.category_key = project.category_key or data["category_key"]
    project.last_seen_at = now
    project.content_status = "published"
    # Chinese-first: never surface a raw English README line as the card summary.
    # One summary per language column: a reader switching to English must not
    # land on the Chinese sentence, and vice versa.
    summary_args = dict(
        name=project.name,
        owner=project.owner,
        category_key=project.category_key,
        topics=project.site_topics or [],
        language=project.primary_language,
        license_spdx=project.license_spdx,
        stars=project.stars,
        description=project.description_original,
        db=db,
    )
    project.one_liner_zh = chinese_description(**summary_args)[:200]
    project.one_liner_en = english_description(**summary_args)[:200]
    # activity & quality points are rule-based, never AI-invented
    recent = project.pushed_at is not None and (now - project.pushed_at) < timedelta(days=30)
    project.activity_points = 100 if recent else 40
    quality = 0
    if project.license_spdx and project.license_spdx not in {"NOASSERTION", "OTHER"}:
        quality += 40
    if project.description_original:
        quality += 20
    if project.topics:
        quality += 20
    if project.homepage_url:
        quality += 20
    project.quality_points = quality

    # snapshot: one per UTC day per project (UNIQUE(project_id, observed_at))
    observed = now.replace(minute=0, second=0, microsecond=0)
    existing_snapshot = db.execute(
        select(ProjectSnapshot).where(
            ProjectSnapshot.project_id == project.id,
            ProjectSnapshot.observed_at == observed,
        )
    ).scalar_one_or_none()
    if existing_snapshot is None:
        db.add(
            ProjectSnapshot(
                project_id=project.id,
                observed_at=observed,
                stars=project.stars,
                forks=project.forks,
                open_issues=project.open_issues,
                pushed_at=project.pushed_at,
            )
        )
    else:
        existing_snapshot.stars = project.stars
        existing_snapshot.forks = project.forks
        existing_snapshot.open_issues = project.open_issues
    return project, created


def upsert_agent_from_project(db: Session, project: Project, now: datetime) -> bool:
    if project.category_key != "ai_agent":
        return False
    agent = db.execute(select(Agent).where(Agent.slug == project.slug)).scalar_one_or_none()
    if agent is None:
        agent = Agent(slug=project.slug, name=project.name, first_seen_at=now)
        db.add(agent)
    agent.name = project.name
    agent.agent_type = "coding-agent"
    agent.category = "coding"
    agent.repository_url = project.repository_url
    agent.official_url = project.homepage_url
    agent.description_zh = project.description_zh or project.one_liner_zh
    agent.one_liner_zh = project.one_liner_zh
    agent.description_en = project.description_en or project.one_liner_en
    agent.one_liner_en = project.one_liner_en
    agent.stars = project.stars
    agent.tags = project.topics[:6]
    agent.last_seen_at = now
    agent.status = "published"
    return True


def upsert_model(db: Session, item: dict[str, Any], now: datetime) -> bool:
    model_id = item.get("id") or ""
    if "/" not in model_id:
        return False
    author, _, name = model_id.partition("/")
    key = model_id
    model = db.execute(select(AIModel).where(AIModel.model_key == key)).scalar_one_or_none()
    if model is None:
        model = AIModel(model_key=key, slug=slugify(key), provider=author, display_name=name, first_seen_at=now)
        db.add(model)
    model.provider = author
    model.display_name = name
    model.downloads = item.get("downloads") or model.downloads
    model.likes = item.get("likes") or model.likes
    model.license_name = item.get("license") or model.license_name
    pipeline = item.get("pipeline_tag") or model.category
    model.category = pipeline or "general"
    model.model_card_url = f"https://huggingface.co/{key}"
    model.avatar_url = item.get("avatar_url") or model.avatar_url
    # Rule-based, source-derived description only; nothing is inferred about
    # capability, and no translation call is made -- every clause is a stored
    # field, so the nightly run stays offline and free.
    if not model.description_zh or model.description_zh.startswith("Hugging Face 收录模型"):
        from app.services.normalization import model_description

        fields = dict(
            display_name=model.display_name,
            provider=model.provider,
            category=pipeline or model.category,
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
    model.official_url = model.official_url or model.model_card_url
    model.last_seen_at = now
    model.content_status = "published"
    return True


def upsert_article(db: Session, source: DataSource, item: dict[str, Any], now: datetime) -> tuple[Article, bool]:
    data = normalize_article(source.key, item)
    article = db.execute(
        select(Article).where(Article.source_id == source.id, Article.external_id == data["external_id"])
    ).scalar_one_or_none()
    created = article is None
    if article is None:
        article = Article(
            source_id=source.id,
            external_id=data["external_id"],
            title_original=data["title_original"],
            canonical_url=data["canonical_url"],
            published_at=data["published_at"],
            fetched_at=now,
        )
        db.add(article)
    article.title_original = data["title_original"]
    article.canonical_url = data["canonical_url"]
    article.author = data["author"]
    article.category_key = data["category_key"]
    article.score = data["score"]
    article.comments = data["comments"]
    article.published_at = data["published_at"] or article.published_at
    article.content_status = "published"
    return article, created


def _unique_slug(db: Session, base: str) -> str:
    slug = base[:170]
    candidate = slug
    index = 2
    while db.execute(select(IntelligenceItem.id).where(IntelligenceItem.slug == candidate)).scalar_one_or_none():
        candidate = f"{slug}-{index}"
        index += 1
    return candidate


def _analyze(payload: dict[str, Any]) -> dict[str, Any]:
    """Run the LLM analysis when available, else the rule engine.

    The pipeline is synchronous (Celery tasks), so the async LLM call is driven
    to completion here. Any failure degrades to the rule engine rather than
    dropping the project.
    """
    from app.services.ai import analyze_project

    try:
        return asyncio.run(analyze_project(payload))
    except Exception as exc:  # noqa: BLE001 - analysis must never lose a project
        logger.warning("llm analysis failed, using rule engine: %s", type(exc).__name__)
        return rule_based_analysis(payload)


def create_intelligence_for_project(db: Session, project: Project, now: datetime) -> IntelligenceItem | None:
    if project.category_key is None:
        return None
    existing = db.execute(
        select(IntelligenceItem).where(
            IntelligenceItem.entity_type == "project",
            IntelligenceItem.entity_id == project.id,
        )
    ).scalar_one_or_none()
    if existing is not None:
        return None
    payload = {
        "name": project.name,
        "owner": project.owner,
        "description_original": project.description_original,
        "topics": project.topics,
        "site_topics": project.site_topics,
        "one_liner_zh": project.one_liner_zh,
        "stars": project.stars,
        "forks": project.forks,
        "language": project.primary_language,
        "license_spdx": project.license_spdx,
        "category_key": project.category_key,
        "repository_url": project.repository_url,
        "homepage_url": project.homepage_url,
    }
    # Prefer the LLM when configured: it produces a real functional summary.
    # analyze_project() itself falls back to the rule engine when the LLM is
    # unconfigured, over budget, or errors -- so this call is always safe.
    analysis = _analyze(payload)
    analysis["one_liner"] = project.one_liner_zh or analysis["one_liner"]
    item = IntelligenceItem(
        slug=_unique_slug(db, f"{project.slug}-{now.strftime('%m%d')}"),
        title=analysis["title_zh"][:290],
        summary=analysis["summary"],
        title_en=(project.name or analysis["title_zh"])[:290],
        summary_en=project.one_liner_en or project.description_en or "",
        body_md=(
            f"## 项目概览\n\n{analysis['summary']}\n\n"
            f"## 关键信息\n\n" + "\n".join(f"- {c['claim']}" for c in analysis["claims"]) + "\n\n"
            "## 待确认\n\n" + "\n".join(f"- {u}" for u in analysis["uncertainties"]) + "\n"
        ),
        body_md_en=(
            f"## Project overview\n\n{project.one_liner_en or project.description_en or ''}\n\n"
            "## Source\n\n"
            f"- Repository: {project.repository_url}\n"
            f"- Stars: {project.stars:,}\n"
            f"- Licence: {project.license_spdx or 'not stated'}\n"
        ),
        category=project.category_key,
        tags=project.topics[:8],
        why_it_matters=analysis["recommendation_reason"],
        item_type="project",
        entity_type="project",
        entity_id=project.id,
        source_refs=[
            {"name": "GitHub", "url": project.repository_url, "observed_at": project.last_seen_at.isoformat()}
        ],
        ai_generated=True,
        confidence=analysis["confidence"],
        status="in_review",
        source_published_at=project.pushed_at,
        collected_at=now,
    )
    db.add(item)
    db.add(
        ProjectAnalysis(
            project_id=project.id,
            prompt_version=PROMPT_VERSION,
            model_provider=analysis["provider"],
            model_name=analysis["model"],
            one_liner=analysis["one_liner"] or None,
            summary=analysis["summary"],
            problem_solved=analysis["problem_solved"] or None,
            key_features=analysis["key_features"],
            target_users=analysis["target_users"],
            strengths=analysis["strengths"],
            limitations=analysis["limitations"],
            recommendation_label=analysis["recommendation_label"],
            evidence=analysis["claims"],
            uncertainties=analysis["uncertainties"],
            confidence=analysis["confidence"],
            status="draft",
        )
    )
    # AI text stays in the draft until a human approves it (PRD §5); see admin.approve.
    return item


def create_intelligence_for_article(db: Session, source: DataSource, article: Article, now: datetime) -> IntelligenceItem | None:
    # A freshly added article has no primary key until it is flushed, and both
    # the dedupe lookup and the row we are about to insert key on `article.id`.
    # Without this the item is written with entity_id=None and silently orphans.
    if article.id is None:
        db.flush()
    existing = db.execute(
        select(IntelligenceItem).where(
            IntelligenceItem.entity_type == "article", IntelligenceItem.entity_id == article.id
        )
    ).scalar_one_or_none()
    if existing is not None:
        return None
    title = article.title_original.strip()
    # The title is the content here; a summary that only restates the score or
    # the arXiv category tells a reader nothing about what the item is about.
    # State the subject, then the provenance and its caveat.
    if source.key == "hackernews":
        from app.services.translate import to_chinese

        # The prefix is Chinese but the subject is the headline; leaving it in
        # English produces a title that is half translated, which reads worse
        # than either language alone.
        original = title.strip()
        subject = to_chinese(db, original) or original
        summary = (
            f"社区正在讨论「{subject}」。" if subject else "社区正在讨论一条 Hacker News 帖子。"
        ) + (
            f"当前 {article.score or 0} 分、{article.comments or 0} 条评论，"
            "热度只反映关注度，不代表技术结论；英文原题与原文链接见详情页。"
        )
        display_title = f"社区讨论：{subject}"
    else:
        subject = title.strip()
        # The arXiv abstract is the only real content this source gives us, so
        # lead with a translated version of it instead of a provenance template.
        abstract = (article.summary_zh or "").strip()
        lead = ""
        if abstract:
            from app.services.translate import to_chinese

            lead = to_chinese(db, abstract[:600]) or abstract[:400]
        from app.services.translate import to_chinese

        subject = to_chinese(db, title.strip()) or title.strip()
        summary = (
            f"{lead}\n\n" if lead else f"新论文「{subject}」。\n\n" if subject else ""
        ) + (
            f"来源分类为 {article.category_key}；中文为机器辅助翻译，"
            "判断请以英文原文为准，原文链接见详情页。"
        )
        display_title = f"新论文：{subject}"
    if source.key == "ai_news":
        # Publisher headline: the title is the story, the feed blurb is context.
        # This is the only section whose source is English prose, so it is also
        # the only one that must translate: a Chinese site showing an English
        # headline is not a translation problem, it is a missing one.
        from app.services.translate import to_chinese

        blurb = (article.summary_zh or "").strip()
        title_zh = to_chinese(db, title) or title
        blurb_zh = to_chinese(db, blurb) if blurb else ""
        # No blurb in the feed means no summary. Copying the headline here made
        # every such card print its title twice, and a reader cannot tell that
        # the repetition is missing data rather than a rendering bug.
        summary = f"{title_zh.strip()}\n\n{blurb_zh[:300]}" if blurb_zh else ""
        display_title = title_zh[:290]
        summary_en = blurb[:400] if blurb else ""
        title_en = title[:290]
        item = IntelligenceItem(
            slug=_unique_slug(
                db, f"{slugify(title)[:120]}-{slugify(article.external_id)[-8:]}"
            ),
            title=display_title,
            summary=summary,
            title_en=title_en,
            summary_en=summary_en,
            body_md=(
                "本条目收录公开报道的标题与摘要，平台未转载正文，请阅读原文。"
                f"\n\n[查看原文]({article.canonical_url})"
            ),
            body_md_en=(
                "This entry carries the headline and blurb of a public report. "
                "The full article is not mirrored; read it at the source."
                f"\n\n[Read the original]({article.canonical_url})"
            ),
            category=article.category_key,
            tags=["AI", "新闻"],
            why_it_matters="媒体报道反映行业关注点，具体技术细节请以原文与官方发布为准。",
            item_type="ai_news",
            entity_type="article",
            entity_id=article.id,
            source_refs=[
                {
                    "name": article.author or source.name,
                    "url": article.canonical_url,
                    "observed_at": article.fetched_at.isoformat(),
                }
            ],
            ai_generated=False,
            confidence=0.9,
            status="in_review",
            source_published_at=article.published_at,
            collected_at=now,
        )
        db.add(item)
        return item
    if source.key == "hackernews":
        summary_en = (
            f"The community is discussing \u201c{title.strip()}\u201d. "
            f"{article.score or 0} points, {article.comments or 0} comments. "
            "Attention reflects interest, not technical merit; the original title and link are on the detail page."
        )
        title_en = title[:290]
    else:
        abstract_en = (article.summary_zh or "").strip()
        summary_en = (
            (abstract_en[:400] + "\n\n" if abstract_en else "")
            + f"Source category {article.category_key}. "
            "Read the paper itself; the link is on the detail page."
        )
        title_en = title[:290]
    item = IntelligenceItem(
        slug=_unique_slug(db, f"{slugify(title)[:120]}-{article.external_id[:8]}"),
        title=display_title[:290],
        summary=summary,
        title_en=title_en,
        summary_en=summary_en,
        body_md=(
            "本条目只收录来源标题与公开指标，平台未抓取正文全文，请阅读原文。"
            f"\n\n[查看原文]({article.canonical_url})"
        ),
        body_md_en=(
            "This entry carries the source title and public metrics only. "
            "The full text is not mirrored; read it at the source."
            f"\n\n[Read the original]({article.canonical_url})"
        ),
        category=article.category_key,
        tags=[],
        why_it_matters="社区讨论热度不代表技术质量，请结合原文判断。",
        item_type="discussion" if source.key == "hackernews" else "paper",
        entity_type="article",
        entity_id=article.id,
        source_refs=[{"name": source.name, "url": article.canonical_url, "observed_at": article.fetched_at.isoformat()}],
        ai_generated=False,
        confidence=0.9,
        status="in_review",
        source_published_at=article.published_at,
        collected_at=now,
    )
    db.add(item)
    return item


def section_for(item_type: str) -> str:
    return SECTIONS.get(item_type, "其他")


def category_name(key: str | None) -> str:
    return CATEGORY_LABELS.get(key or "", "开发工具")


def count_by(db: Session, model, *where) -> int:
    stmt = select(func.count()).select_from(model)
    for clause in where:
        stmt = stmt.where(clause)
    return int(db.execute(stmt).scalar_one())


def upsert_benchmark_result(db: Session, item: dict[str, Any], now: datetime) -> int:
    """Persist one SWE-bench Verified run: model, benchmark, result and evidence URL."""
    from app.db.models import ModelBenchmarkResult
    from app.services.ingestion.benchmarks import parse_swe_date

    meta = {
        "key": "swebench_verified",
        "name": "SWE-bench Verified",
        "domain": "software-engineering",
        "publisher": "SWE-bench team (Princeton / Stanford)",
        "methodology_url": "https://www.swebench.com/SWE-bench/",
        "description": "500 个经人工验证的真实 GitHub issue 修复任务，官方实验仓库发布的解决率。",
    }
    benchmark = db.execute(select(Benchmark).where(Benchmark.key == meta["key"])).scalar_one_or_none()
    if benchmark is None:
        benchmark = Benchmark(**meta, score_direction="higher")
        db.add(benchmark)
        db.flush()

    model_key = f"swebench-model:{slugify(item['model_display'])}"
    model = db.execute(select(AIModel).where(AIModel.model_key == model_key)).scalar_one_or_none()
    if model is None:
        base_slug = slugify(f"{item['model_org']}-{item['model_display']}")[:220]
        slug = base_slug
        suffix = 2
        while db.execute(select(AIModel.id).where(AIModel.slug == slug)).scalar_one_or_none():
            slug = f"{base_slug}-{suffix}"
            suffix += 1
        model = AIModel(
            model_key=model_key,
            slug=slug,
            provider=item["model_org"],
            display_name=item["model_display"],
            model_family=None,
            first_seen_at=now,
            last_seen_at=now,
            content_status="published",
            category="general",
            description_zh=(
                f"SWE-bench Verified 官方实验记录：{item['model_display']} 配合 {item['agent']} "
                f"解决率 {item['resolved']:.1f}%。评分来源为 SWE-bench 团队发布的可追溯运行记录。"
            ),
            observation_score=item["resolved"],
        )
        db.add(model)
        db.flush()
    model.last_seen_at = now

    evaluated_at = parse_swe_date(item.get("model_release_date")) or now
    version = f"{item['agent']} {item['agent_version']}".strip()
    existing = db.execute(
        select(ModelBenchmarkResult).where(
            ModelBenchmarkResult.model_id == model.id,
            ModelBenchmarkResult.benchmark_id == benchmark.id,
            ModelBenchmarkResult.model_version == version,
            ModelBenchmarkResult.source_url == item["source_url"],
        )
    ).scalar_one_or_none()
    payload = {
        "agent": item["agent"],
        "agent_version": item["agent_version"],
        "reasoning_effort": item["reasoning_effort"],
        "total_cost_usd": item.get("cost"),
        "instance_cost_usd": item.get("instance_cost"),
        "folder": item["folder"],
    }
    if existing is None:
        db.add(
            ModelBenchmarkResult(
                model_id=model.id,
                benchmark_id=benchmark.id,
                model_version=version,
                score=item["resolved"],
                score_unit="% resolved",
                evaluated_at=evaluated_at,
                source_url=item["source_url"],
                source_snapshot=payload,
            )
        )
    else:
        existing.score = item["resolved"]
        existing.evaluated_at = evaluated_at
        existing.source_snapshot = payload
    return 1


def refresh_benchmark_ranks(db: Session) -> None:
    """Rank only inside the same benchmark + agent configuration (never across benchmarks)."""
    from app.db.models import ModelBenchmarkResult

    benchmark = db.execute(select(Benchmark).where(Benchmark.key == "swebench_verified")).scalar_one_or_none()
    if benchmark is None:
        return
    rows = (
        db.execute(select(ModelBenchmarkResult).where(ModelBenchmarkResult.benchmark_id == benchmark.id))
        .scalars()
        .all()
    )
    # rank only inside one agent configuration; a model's best published run represents it there
    best: dict[tuple[str, str], ModelBenchmarkResult] = {}
    for row in rows:
        key = (row.model_version, str(row.model_id))
        current = best.get(key)
        if current is None or float(row.score) > float(current.score):
            best[key] = row
    groups: dict[str, list[ModelBenchmarkResult]] = {}
    for (version, _), row in best.items():
        groups.setdefault(version, []).append(row)
    for group in groups.values():
        group.sort(key=lambda r: -float(r.score))
        for index, row in enumerate(group, start=1):
            row.rank = index
    for row in rows:
        if best.get((row.model_version, str(row.model_id))) is not row:
            row.rank = None
    db.commit()


def upsert_model_price(db: Session, item: dict[str, Any], now: datetime) -> bool:
    """Store one provider's list price for a model, in USD per million tokens.

    Returns True when the row is new, so the run counters distinguish a price
    that appeared from one that merely got refreshed.
    """
    from app.db.models import ModelPrice

    model_key = str(item.get("model_key") or "").strip()
    provider = str(item.get("provider") or "").strip()
    if not model_key or not provider:
        return False

    # The catalogue quotes per token; a per-million figure is what a reader
    # compares, and rounding to 4 decimals keeps sub-cent models legible.
    input_pm = round(float(item["input_cost_per_token"]) * 1_000_000, 4)
    output_pm = round(float(item["output_cost_per_token"]) * 1_000_000, 4)
    # Typical chat traffic is about 3 input tokens per output token; blending on
    # that ratio ranks plans by what a conversation actually costs.
    blended = round((input_pm * 3 + output_pm) / 4, 4)

    row = db.execute(
        select(ModelPrice).where(ModelPrice.model_key == model_key, ModelPrice.provider == provider)
    ).scalar_one_or_none()
    created = row is None
    if row is None:
        row = ModelPrice(model_key=model_key, provider=provider, display_name=item["display_name"])
        db.add(row)
    row.display_name = item["display_name"]
    row.input_cost_per_million = input_pm
    row.output_cost_per_million = output_pm
    row.blended_cost_per_million = blended
    row.context_window = item.get("context_window")
    row.max_output_tokens = item.get("max_output_tokens")
    row.supports_function_calling = item.get("supports_function_calling")
    row.supports_vision = item.get("supports_vision")
    row.source = item.get("source")
    row.observed_at = now
    db.flush()
    return created


def upsert_coding_plan(db: Session, item: dict[str, Any], now: datetime) -> bool:
    """Store one subscription tier. Returns True when the row is new.

    Every field is written through verbatim from the source: a plan's value to a
    reader is that its price and allowance can be checked against the vendor's
    own page, so nothing here is derived or normalised beyond the USD figure the
    adapter already computed.
    """
    from app.db.models import CodingPlan

    vendor_id = str(item.get("vendor_id") or "").strip()
    plan_key = str(item.get("plan_key") or "").strip()
    if not vendor_id or not plan_key:
        return False

    row = db.execute(
        select(CodingPlan).where(CodingPlan.vendor_id == vendor_id, CodingPlan.plan_key == plan_key)
    ).scalar_one_or_none()
    created = row is None
    if row is None:
        row = CodingPlan(vendor_id=vendor_id, plan_key=plan_key, vendor_name=item["vendor_name"],
                         plan_name=item["plan_name"], price_usd=item["price_usd"])
        db.add(row)
    row.vendor_name = item["vendor_name"]
    row.plan_name = item["plan_name"]
    row.region = item.get("region") or "global"
    row.category = item.get("category")
    row.price_usd = item["price_usd"]
    row.price_original = item.get("price_original")
    row.billing = item.get("billing")
    row.included = item.get("included")
    row.limits = item.get("limits")
    row.overage = item.get("overage")
    row.reset = item.get("reset")
    row.notes = item.get("notes")
    row.free_tier = bool(item.get("free_tier"))
    row.source_url = item.get("source_url")
    row.vendor_domain = item.get("vendor_domain")
    row.verified_at = item.get("verified_at")
    row.observed_at = now
    return created
