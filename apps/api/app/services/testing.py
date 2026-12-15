"""Business rules and queries for the /testing channel.

Two responsibilities live here:

* publishing gates -- editorial minimums that decide whether a draft may go
  public (PRD 4.2 and 8.4). They are pure functions so they can be unit-tested
  without a database and reused by the admin editor and the publish routes;
* read/write queries -- published-only reads for the public site and the full
  status-aware reads the admin needs.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.db.models import Project, TestingReview, TestingTool
from app.schemas.testing import (
    CategoryCard,
    FeatureOut,
    ReviewAdminOut,
    ReviewCard,
    ReviewDetail,
    ReviewIn,
    ReviewPatch,
    SeoOut,
    SubscribeInfo,
    TestingOverview,
    ToolAdminOut,
    ToolCard,
    ToolDetail,
    ToolIn,
    ToolPatch,
)
from app.services import queries
from app.services.testing_taxonomy import (
    CATEGORY_NAMES,
    DEPLOYMENTS,
    PRICING_MODELS,
    REVIEW_STATUSES,
    STATUSES,
    VERDICTS,
    category_count_map,
)

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
VERIFY_WINDOW_DAYS = 90
SUMMARY_MIN = 40
SUMMARY_MAX = 200
DESCRIPTION_MIN_CJK = 300
REVIEW_BODY_MIN_CJK = 800
TOOL_SORTS = ("featured", "score", "updated", "name")

TOOL_NON_NULLABLE = frozenset(
    {"slug", "name", "website_url", "category_key", "summary_zh", "description_md_zh", "pricing_model", "deployment", "verdict"}
)
REVIEW_NON_NULLABLE = frozenset({"slug", "title", "body_md", "verdict", "author"})

TOOL_VALIDATION_FIELDS = (
    "summary_zh",
    "description_md_zh",
    "pros",
    "cons",
    "best_for",
    "not_for",
    "pricing_model",
    "price_note",
    "deployment",
    "last_verified_at",
    "website_url",
    "category_key",
    "verdict",
    "editor_score",
)


# --------------------------------------------------------------------------- #
# small helpers
# --------------------------------------------------------------------------- #


def cjk_count(text: str | None) -> int:
    if not text:
        return 0
    return sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")


def _text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _field(record: Any, key: str) -> Any:
    if isinstance(record, Mapping):
        return record.get(key)
    return getattr(record, key, None)


def _string_list(value: Any) -> list[str]:
    if isinstance(value, str):
        items = [value]
    elif isinstance(value, list | tuple):
        items = list(value)
    else:
        return []
    return [text for text in (_text(item) for item in items) if text]


def _as_date(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None
    return None


def _as_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def weekly_issue(today: date | None = None) -> str:
    """ISO week label, e.g. 2026-W50 -- what the newsletter header shows."""
    day = today or date.today()
    year, week, _ = day.isocalendar()
    return f"{year}-W{week:02d}"


def split_values(values: Sequence[str] | str | None) -> list[str]:
    """`?pricing=free,paid` and `?pricing=free&pricing=paid` both work."""
    if not values:
        return []
    if isinstance(values, str):
        values = [values]
    out: list[str] = []
    for raw in values:
        out.extend(part.strip() for part in str(raw).split(",") if part.strip())
    return out


# --------------------------------------------------------------------------- #
# validation
# --------------------------------------------------------------------------- #


def validate_enum(field: str, value: Any, allowed: Sequence[str]) -> None:
    if value is None:
        return
    if value not in allowed:
        raise AppError(
            "VALIDATION_ERROR",
            f"{field} 取值无效",
            status_code=422,
            details=[{"field": field, "message": f"可选值：{', '.join(allowed)}"}],
        )


def validate_slug(slug: str | None) -> None:
    if not slug or not SLUG_RE.match(slug) or len(slug) > 180:
        raise AppError(
            "VALIDATION_ERROR",
            "slug 只能是小写字母、数字和连字符",
            status_code=422,
            details=[{"field": "slug", "message": "示例：playwright-mcp"}],
        )


def validate_editor_score(score: Any) -> None:
    if score is None:
        return
    value = _as_float(score)
    if value is None or not 0 <= value <= 100:
        raise AppError(
            "VALIDATION_ERROR",
            "editor_score 需在 0–100 之间",
            status_code=422,
            details=[{"field": "editor_score", "message": "0–100，或留空"}],
        )


def tool_publish_problems(tool: Mapping[str, Any] | TestingTool) -> list[str]:
    """Everything blocking publication, one human-readable line per field."""
    problems: list[str] = []

    summary = _text(_field(tool, "summary_zh"))
    if not SUMMARY_MIN <= len(summary) <= SUMMARY_MAX:
        problems.append(f"summary_zh: 需 {SUMMARY_MIN}–{SUMMARY_MAX} 字，当前 {len(summary)} 字")

    description_cjk = cjk_count(_text(_field(tool, "description_md_zh")))
    if description_cjk < DESCRIPTION_MIN_CJK:
        problems.append(f"description_md_zh: 需 ≥{DESCRIPTION_MIN_CJK} 个中文字符，当前 {description_cjk}")

    for field, minimum in (("pros", 3), ("cons", 3), ("best_for", 1), ("not_for", 1)):
        items = _string_list(_field(tool, field))
        if len(items) < minimum:
            problems.append(f"{field}: 至少 {minimum} 条，当前 {len(items)}")

    pricing = _text(_field(tool, "pricing_model")) or "unknown"
    if pricing == "unknown" or pricing not in PRICING_MODELS:
        problems.append("pricing_model: 需为具体定价模式，不能是 unknown")

    if not _text(_field(tool, "price_note")):
        problems.append("price_note: 需填写具体价格或“免费/需询价”")

    deployment = _text(_field(tool, "deployment")) or "unknown"
    if deployment == "unknown" or deployment not in DEPLOYMENTS:
        problems.append("deployment: 需为具体部署方式，不能是 unknown")

    verified = _as_date(_field(tool, "last_verified_at"))
    if verified is None:
        problems.append(f"last_verified_at: 需在 {VERIFY_WINDOW_DAYS} 天内核验过")
    else:
        age = (date.today() - verified).days
        if age > VERIFY_WINDOW_DAYS or age < 0:
            problems.append(f"last_verified_at: 需在 {VERIFY_WINDOW_DAYS} 天内核验过，当前 {verified.isoformat()}")

    website = _text(_field(tool, "website_url"))
    if not website.startswith("https://"):
        problems.append("website_url: 需以 https:// 开头")

    category = _text(_field(tool, "category_key"))
    if category not in CATEGORY_NAMES:
        problems.append("category_key: 未知分类")

    verdict = _text(_field(tool, "verdict"))
    if verdict not in VERDICTS:
        problems.append("verdict: 未知结论")

    score = _as_float(_field(tool, "editor_score"))
    if _field(tool, "editor_score") is not None and (score is None or not 0 <= score <= 100):
        problems.append("editor_score: 需在 0–100 之间")

    return problems


def review_publish_problems(review: Mapping[str, Any] | TestingReview) -> list[str]:
    problems: list[str] = []
    body_cjk = cjk_count(_text(_field(review, "body_md")))
    if body_cjk < REVIEW_BODY_MIN_CJK:
        problems.append(f"body_md: 需 ≥{REVIEW_BODY_MIN_CJK} 个中文字符，当前 {body_cjk}")
    verdict = _text(_field(review, "verdict"))
    if verdict not in VERDICTS:
        problems.append("verdict: 未知结论")
    return problems


def ensure_tool_publishable(tool: Mapping[str, Any] | TestingTool) -> None:
    problems = tool_publish_problems(tool)
    if problems:
        raise AppError(
            "TOOL_NOT_READY",
            "发布前需补齐：" + "；".join(problems),
            status_code=422,
            details=problems,
        )


def ensure_review_publishable(review: Mapping[str, Any] | TestingReview) -> None:
    problems = review_publish_problems(review)
    if problems:
        raise AppError(
            "REVIEW_NOT_READY",
            "发布前需补齐：" + "；".join(problems),
            status_code=422,
            details=problems,
        )


def _validate_tool_fields(data: Mapping[str, Any]) -> None:
    validate_enum("pricing_model", data.get("pricing_model"), PRICING_MODELS)
    validate_enum("deployment", data.get("deployment"), DEPLOYMENTS)
    validate_enum("verdict", data.get("verdict"), VERDICTS)
    category = data.get("category_key")
    if category is not None and category not in CATEGORY_NAMES:
        raise AppError(
            "VALIDATION_ERROR",
            "category_key 取值无效",
            status_code=422,
            details=[{"field": "category_key", "message": f"可选值：{', '.join(CATEGORY_NAMES)}"}],
        )
    validate_editor_score(data.get("editor_score"))


def _reject_null_non_nullable(data: Mapping[str, Any], guarded: frozenset[str]) -> None:
    nulls = [field for field in guarded if field in data and data[field] is None]
    if nulls:
        raise AppError(
            "VALIDATION_ERROR",
            "以下字段不能为空：" + "、".join(nulls),
            status_code=422,
            details=[{"field": field, "message": "不能为空"} for field in nulls],
        )


def _merged_tool_state(tool: TestingTool, changes: Mapping[str, Any]) -> dict[str, Any]:
    state = {field: getattr(tool, field, None) for field in TOOL_VALIDATION_FIELDS}
    state.update(changes)
    return state


def _merged_review_state(review: TestingReview, changes: Mapping[str, Any]) -> dict[str, Any]:
    return {"body_md": changes.get("body_md", review.body_md), "verdict": changes.get("verdict", review.verdict)}


# --------------------------------------------------------------------------- #
# serializers
# --------------------------------------------------------------------------- #


def tool_card(tool: TestingTool) -> ToolCard:
    return ToolCard(
        slug=tool.slug,
        name=tool.name,
        vendor=tool.vendor,
        category_key=tool.category_key,
        category_name=CATEGORY_NAMES.get(tool.category_key, tool.category_key),
        summary_zh=tool.summary_zh or "",
        pricing_model=tool.pricing_model,
        price_note=tool.price_note,
        deployment=tool.deployment,
        verdict=tool.verdict,
        editor_score=float(tool.editor_score) if tool.editor_score is not None else None,
        logo_url=tool.logo_url,
        featured_rank=tool.featured_rank,
        last_verified_at=tool.last_verified_at,
    )


def review_card(review: TestingReview, tool_name: str | None = None) -> ReviewCard:
    return ReviewCard(
        slug=review.slug,
        title=review.title,
        dek=review.dek,
        verdict=review.verdict,
        tested_at=review.tested_at,
        author=review.author,
        tool_name=tool_name,
        cover_image_url=review.cover_image_url,
        published_at=review.published_at,
    )


def _features(rows: Any) -> list[FeatureOut]:
    out: list[FeatureOut] = []
    for row in rows or []:
        if isinstance(row, Mapping):
            title = _text(row.get("title"))
            if title:
                out.append(FeatureOut(title=title, body=_text(row.get("body"))))
        elif _text(row):
            out.append(FeatureOut(title=_text(row)))
    return out


def admin_tool_out(tool: TestingTool) -> ToolAdminOut:
    return ToolAdminOut(
        id=tool.id,
        slug=tool.slug,
        name=tool.name,
        vendor=tool.vendor,
        website_url=tool.website_url,
        repo_url=tool.repo_url,
        project_id=tool.project_id,
        logo_url=tool.logo_url,
        category_key=tool.category_key,
        category_name=CATEGORY_NAMES.get(tool.category_key, tool.category_key),
        summary_zh=tool.summary_zh or "",
        summary_en=tool.summary_en,
        description_md_zh=tool.description_md_zh or "",
        description_md_en=tool.description_md_en,
        pricing_model=tool.pricing_model,
        price_note=tool.price_note,
        deployment=tool.deployment,
        features=_features(tool.features),
        pros=list(tool.pros or []),
        cons=list(tool.cons or []),
        best_for=list(tool.best_for or []),
        not_for=list(tool.not_for or []),
        editor_score=float(tool.editor_score) if tool.editor_score is not None else None,
        verdict=tool.verdict,
        tested_at=tool.tested_at,
        last_verified_at=tool.last_verified_at,
        status=tool.status,
        featured_rank=tool.featured_rank,
        sponsor_label=tool.sponsor_label,
        seo_title=tool.seo_title,
        seo_description=tool.seo_description,
        created_at=tool.created_at,
        updated_at=tool.updated_at,
    )


def admin_review_out(review: TestingReview, tool_name: str | None = None) -> ReviewAdminOut:
    return ReviewAdminOut(
        id=review.id,
        slug=review.slug,
        tool_id=review.tool_id,
        tool_name=tool_name,
        title=review.title,
        dek=review.dek,
        body_md=review.body_md or "",
        body_md_en=review.body_md_en,
        verdict=review.verdict,
        tested_at=review.tested_at,
        test_env=dict(review.test_env or {}),
        author=review.author,
        cover_image_url=review.cover_image_url,
        status=review.status,
        published_at=review.published_at,
        seo_title=review.seo_title,
        seo_description=review.seo_description,
        created_at=review.created_at,
        updated_at=review.updated_at,
    )


def _tool_name_map(db: Session, tool_ids: Sequence[Any], *, published_only: bool = False) -> dict[Any, str]:
    ids = {tool_id for tool_id in tool_ids if tool_id is not None}
    if not ids:
        return {}
    stmt = select(TestingTool.id, TestingTool.name).where(TestingTool.id.in_(ids))
    if published_only:
        stmt = stmt.where(TestingTool.status == "published")
    rows = db.execute(stmt).all()
    return {row[0]: row[1] for row in rows}


# --------------------------------------------------------------------------- #
# public reads
# --------------------------------------------------------------------------- #


def categories(db: Session) -> list[CategoryCard]:
    rows = db.execute(
        select(TestingTool.category_key, func.count())
        .where(TestingTool.status == "published")
        .group_by(TestingTool.category_key)
    ).all()
    return [CategoryCard(**row) for row in category_count_map(rows)]


def overview(db: Session) -> TestingOverview:
    published = TestingTool.status == "published"
    total_tools = int(db.execute(select(func.count()).select_from(TestingTool).where(published)).scalar_one())
    total_reviews = int(
        db.execute(select(func.count()).select_from(TestingReview).where(TestingReview.status == "published")).scalar_one()
    )
    last_verified_at = db.execute(select(func.max(TestingTool.last_verified_at)).where(published)).scalar_one()

    featured_rows = (
        db.execute(
            select(TestingTool)
            .where(published, TestingTool.featured_rank.is_not(None))
            .order_by(TestingTool.featured_rank.asc(), TestingTool.name.asc())
            .limit(6)
        )
        .scalars()
        .all()
    )
    review_rows = (
        db.execute(
            select(TestingReview)
            .where(TestingReview.status == "published")
            .order_by(TestingReview.published_at.desc().nullslast(), TestingReview.created_at.desc())
            .limit(3)
        )
        .scalars()
        .all()
    )
    names = _tool_name_map(db, [review.tool_id for review in review_rows], published_only=True)
    return TestingOverview(
        total_tools=total_tools,
        total_reviews=total_reviews,
        last_verified_at=last_verified_at,
        featured=[tool_card(tool) for tool in featured_rows],
        categories=categories(db),
        latest_reviews=[review_card(review, names.get(review.tool_id)) for review in review_rows],
        daily_items=[],
        subscribe=SubscribeInfo(weekly_issue=weekly_issue(), subscriber_count=0),
    )


def _published_tool_stmt():
    return select(TestingTool).where(TestingTool.status == "published")


def _apply_tool_filters(
    stmt,
    *,
    q: str | None,
    category: str | None,
    pricing: Sequence[str] | None,
    deployment: Sequence[str] | None,
    verdict: Sequence[str] | None,
):
    category_values = [category] if category else []
    pricing_values = split_values(pricing)
    deployment_values = split_values(deployment)
    verdict_values = split_values(verdict)
    for field, values, allowed in (
        ("category_key", category_values, tuple(CATEGORY_NAMES)),
        ("pricing_model", pricing_values, PRICING_MODELS),
        ("deployment", deployment_values, DEPLOYMENTS),
        ("verdict", verdict_values, VERDICTS),
    ):
        for item in values:
            validate_enum(field, item, allowed)
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                TestingTool.name.ilike(pattern),
                TestingTool.vendor.ilike(pattern),
                TestingTool.summary_zh.ilike(pattern),
            )
        )
    if category:
        stmt = stmt.where(TestingTool.category_key == category)
    if pricing_values:
        stmt = stmt.where(TestingTool.pricing_model.in_(pricing_values))
    if deployment_values:
        stmt = stmt.where(TestingTool.deployment.in_(deployment_values))
    if verdict_values:
        stmt = stmt.where(TestingTool.verdict.in_(verdict_values))
    return stmt


def _tool_order(sort: str):
    if sort == "score":
        return (TestingTool.editor_score.desc().nullslast(), TestingTool.name.asc())
    if sort == "updated":
        return (TestingTool.updated_at.desc(), TestingTool.name.asc())
    if sort == "name":
        return (TestingTool.name.asc(),)
    if sort == "featured":
        return (
            TestingTool.featured_rank.asc().nullslast(),
            TestingTool.editor_score.desc().nullslast(),
            TestingTool.name.asc(),
        )
    raise AppError("VALIDATION_ERROR", "sort 取值无效", status_code=422)


def list_tools(
    db: Session,
    *,
    q: str | None = None,
    category: str | None = None,
    pricing: Sequence[str] | None = None,
    deployment: Sequence[str] | None = None,
    verdict: Sequence[str] | None = None,
    sort: str = "featured",
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[ToolCard], int]:
    stmt = _apply_tool_filters(
        _published_tool_stmt(), q=q, category=category, pricing=pricing, deployment=deployment, verdict=verdict
    )
    total = int(db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one())
    rows = (
        db.execute(stmt.order_by(*_tool_order(sort)).offset((page - 1) * page_size).limit(page_size))
        .scalars()
        .all()
    )
    return [tool_card(tool) for tool in rows], total


def tool_detail(db: Session, slug: str) -> ToolDetail | None:
    tool = db.execute(_published_tool_stmt().where(TestingTool.slug == slug)).scalar_one_or_none()
    if tool is None:
        return None
    project = None
    if tool.project_id:
        project_row = db.get(Project, tool.project_id)
        if project_row is not None:
            project = queries.project_card(project_row)
    review_rows = (
        db.execute(
            select(TestingReview)
            .where(TestingReview.tool_id == tool.id, TestingReview.status == "published")
            .order_by(TestingReview.published_at.desc().nullslast(), TestingReview.created_at.desc())
        )
        .scalars()
        .all()
    )
    return ToolDetail(
        **tool_card(tool).model_dump(),
        description_md_zh=tool.description_md_zh or "",
        description_md_en=tool.description_md_en,
        features=_features(tool.features),
        pros=list(tool.pros or []),
        cons=list(tool.cons or []),
        best_for=list(tool.best_for or []),
        not_for=list(tool.not_for or []),
        tested_at=tool.tested_at,
        website_url=tool.website_url,
        repo_url=tool.repo_url,
        sponsor_label=tool.sponsor_label,
        project=project,
        reviews=[review_card(review, tool.name) for review in review_rows],
        seo=SeoOut(
            title=tool.seo_title or tool.name,
            description=tool.seo_description or tool.summary_zh or None,
        ),
    )


def list_reviews(db: Session, *, page: int = 1, page_size: int = 20) -> tuple[list[ReviewCard], int]:
    stmt = select(TestingReview).where(TestingReview.status == "published")
    total = int(db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one())
    rows = (
        db.execute(
            stmt.order_by(TestingReview.published_at.desc().nullslast(), TestingReview.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .scalars()
        .all()
    )
    names = _tool_name_map(db, [review.tool_id for review in rows], published_only=True)
    return [review_card(review, names.get(review.tool_id)) for review in rows], total


def review_detail(db: Session, slug: str) -> ReviewDetail | None:
    review = db.execute(
        select(TestingReview).where(TestingReview.slug == slug, TestingReview.status == "published")
    ).scalar_one_or_none()
    if review is None:
        return None
    tool = None
    if review.tool_id:
        tool = db.execute(
            select(TestingTool).where(TestingTool.id == review.tool_id, TestingTool.status == "published")
        ).scalar_one_or_none()
    return ReviewDetail(
        **review_card(review, tool.name if tool else None).model_dump(),
        body_md=review.body_md or "",
        body_md_en=review.body_md_en,
        test_env=dict(review.test_env or {}),
        seo=SeoOut(
            title=review.seo_title or review.title,
            description=review.seo_description or review.dek,
        ),
        tool=tool_card(tool) if tool is not None else None,
    )


# --------------------------------------------------------------------------- #
# admin reads
# --------------------------------------------------------------------------- #


def get_tool(db: Session, tool_id: Any) -> TestingTool | None:
    return db.get(TestingTool, tool_id)


def get_review(db: Session, review_id: Any) -> TestingReview | None:
    return db.get(TestingReview, review_id)


def admin_list_tools(
    db: Session,
    *,
    status: str | None = None,
    q: str | None = None,
    category: str | None = None,
    pricing: Sequence[str] | None = None,
    deployment: Sequence[str] | None = None,
    verdict: Sequence[str] | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[ToolAdminOut], int]:
    validate_enum("status", status, STATUSES)
    stmt = select(TestingTool)
    if status:
        stmt = stmt.where(TestingTool.status == status)
    stmt = _apply_tool_filters(
        stmt, q=q, category=category, pricing=pricing, deployment=deployment, verdict=verdict
    )
    total = int(db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one())
    rows = (
        db.execute(
            stmt.order_by(TestingTool.updated_at.desc(), TestingTool.name.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .scalars()
        .all()
    )
    return [admin_tool_out(tool) for tool in rows], total


def admin_list_reviews(
    db: Session,
    *,
    status: str | None = None,
    verdict: str | None = None,
    q: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[ReviewAdminOut], int]:
    validate_enum("status", status, REVIEW_STATUSES)
    validate_enum("verdict", verdict, VERDICTS)
    stmt = select(TestingReview)
    if status:
        stmt = stmt.where(TestingReview.status == status)
    if verdict:
        stmt = stmt.where(TestingReview.verdict == verdict)
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(or_(TestingReview.title.ilike(pattern), TestingReview.slug.ilike(pattern)))
    total = int(db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one())
    rows = (
        db.execute(
            stmt.order_by(TestingReview.updated_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .scalars()
        .all()
    )
    names = _tool_name_map(db, [review.tool_id for review in rows])
    return [admin_review_out(review, names.get(review.tool_id)) for review in rows], total


# --------------------------------------------------------------------------- #
# admin writes
# --------------------------------------------------------------------------- #


def _ensure_slug_free(db: Session, model, slug: str, exclude_id: Any = None) -> None:
    stmt = select(model.id).where(model.slug == slug)
    if exclude_id is not None:
        stmt = stmt.where(model.id != exclude_id)
    if db.execute(stmt).scalar_one_or_none() is not None:
        raise AppError("SLUG_TAKEN", f"slug 已存在：{slug}", status_code=409)


def _ensure_project_binding(db: Session, project_id: Any, exclude_id: Any = None) -> None:
    if project_id is None:
        return
    if db.get(Project, project_id) is None:
        raise AppError(
            "VALIDATION_ERROR",
            "project_id 指向的项目不存在",
            status_code=422,
            details=[{"field": "project_id", "message": "先收录该项目，或留空"}],
        )
    stmt = select(TestingTool.id).where(TestingTool.project_id == project_id)
    if exclude_id is not None:
        stmt = stmt.where(TestingTool.id != exclude_id)
    if db.execute(stmt).scalar_one_or_none() is not None:
        raise AppError("PROJECT_ALREADY_BOUND", "该项目已绑定其他测试工具", status_code=409)


def create_tool(db: Session, payload: ToolIn) -> TestingTool:
    data = payload.model_dump()
    validate_slug(data["slug"])
    _validate_tool_fields(data)
    _ensure_slug_free(db, TestingTool, data["slug"])
    _ensure_project_binding(db, data.get("project_id"))
    tool = TestingTool(**data, status="draft")
    db.add(tool)
    db.commit()
    db.refresh(tool)
    return tool


def update_tool(db: Session, tool: TestingTool, payload: ToolPatch) -> TestingTool:
    data = payload.model_dump(exclude_unset=True)
    _reject_null_non_nullable(data, TOOL_NON_NULLABLE)
    status = data.pop("status", None)
    if "slug" in data:
        validate_slug(data["slug"])
        _ensure_slug_free(db, TestingTool, data["slug"], exclude_id=tool.id)
    _validate_tool_fields(data)
    if "project_id" in data:
        _ensure_project_binding(db, data["project_id"], exclude_id=tool.id)
    if status is not None:
        validate_enum("status", status, STATUSES)
        if status == "published":
            ensure_tool_publishable(_merged_tool_state(tool, data))
    for key, value in data.items():
        setattr(tool, key, value)
    if status is not None:
        tool.status = status
    db.commit()
    db.refresh(tool)
    return tool


def publish_tool(db: Session, tool: TestingTool) -> TestingTool:
    ensure_tool_publishable(tool)
    tool.status = "published"
    db.commit()
    db.refresh(tool)
    return tool


def archive_tool(db: Session, tool: TestingTool) -> TestingTool:
    tool.status = "archived"
    db.commit()
    db.refresh(tool)
    return tool


def verify_tool(db: Session, tool: TestingTool, verified_at: date | None = None) -> TestingTool:
    stamp = verified_at or date.today()
    if stamp > date.today():
        raise AppError(
            "VALIDATION_ERROR",
            "last_verified_at 不能晚于今天",
            status_code=422,
            details=[{"field": "last_verified_at", "message": "不能是未来日期"}],
        )
    tool.last_verified_at = stamp
    db.commit()
    db.refresh(tool)
    return tool


def create_review(db: Session, payload: ReviewIn) -> TestingReview:
    data = payload.model_dump()
    validate_slug(data["slug"])
    validate_enum("verdict", data["verdict"], VERDICTS)
    _ensure_slug_free(db, TestingReview, data["slug"])
    if data.get("tool_id") is not None and db.get(TestingTool, data["tool_id"]) is None:
        raise AppError(
            "VALIDATION_ERROR",
            "tool_id 指向的工具不存在",
            status_code=422,
            details=[{"field": "tool_id", "message": "先创建工具，或留空"}],
        )
    review = TestingReview(**data, status="draft")
    db.add(review)
    db.commit()
    db.refresh(review)
    return review


def update_review(db: Session, review: TestingReview, payload: ReviewPatch) -> TestingReview:
    data = payload.model_dump(exclude_unset=True)
    _reject_null_non_nullable(data, REVIEW_NON_NULLABLE)
    status = data.pop("status", None)
    if "slug" in data:
        validate_slug(data["slug"])
        _ensure_slug_free(db, TestingReview, data["slug"], exclude_id=review.id)
    if "verdict" in data:
        validate_enum("verdict", data["verdict"], VERDICTS)
    if "tool_id" in data and data["tool_id"] is not None and db.get(TestingTool, data["tool_id"]) is None:
        raise AppError("VALIDATION_ERROR", "tool_id 指向的工具不存在", status_code=422)
    publishing = status == "published"
    if status is not None:
        validate_enum("status", status, REVIEW_STATUSES)
    if publishing:
        ensure_review_publishable(_merged_review_state(review, data))
    for key, value in data.items():
        setattr(review, key, value)
    if status is not None:
        review.status = status
    if publishing and review.published_at is None:
        review.published_at = datetime.now(UTC)
    db.commit()
    db.refresh(review)
    return review


def publish_review(db: Session, review: TestingReview) -> TestingReview:
    ensure_review_publishable(review)
    review.status = "published"
    if review.published_at is None:
        review.published_at = datetime.now(UTC)
    db.commit()
    db.refresh(review)
    return review


__all__ = [
    "admin_list_reviews",
    "admin_list_tools",
    "admin_review_out",
    "admin_tool_out",
    "archive_tool",
    "categories",
    "cjk_count",
    "create_review",
    "create_tool",
    "ensure_review_publishable",
    "ensure_tool_publishable",
    "get_review",
    "get_tool",
    "list_reviews",
    "list_tools",
    "overview",
    "publish_review",
    "publish_tool",
    "review_detail",
    "review_publish_problems",
    "tool_detail",
    "tool_publish_problems",
    "update_review",
    "update_tool",
    "validate_editor_score",
    "validate_enum",
    "validate_slug",
    "verify_tool",
    "weekly_issue",
]
