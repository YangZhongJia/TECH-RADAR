from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Agent, AIModel, Project, RankingDefinition, RankingEntry

METHODOLOGY_VERSION = "v1"


def percentile_rank(values: Iterable[float]) -> list[float]:
    """Percentile rank 0-100 using average ties. Missing values are excluded by the caller."""
    data = list(values)
    n = len(data)
    if n == 0:
        return []
    if n == 1:
        return [100.0]
    order = sorted(range(n), key=lambda i: data[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and data[order[j + 1]] == data[order[i]]:
            j += 1
        avg_rank = (i + j) / 2
        pct = (avg_rank / (n - 1)) * 100.0
        for k in range(i, j + 1):
            ranks[order[k]] = round(pct, 2)
        i = j + 1
    return ranks


def log1p_safe(value: float | None) -> float:
    if value is None:
        return 0.0
    return math.log1p(max(value, 0))


@dataclass
class RankedProject:
    project: Project
    score: float
    breakdown: dict[str, float] = field(default_factory=dict)


WEIGHTS = {
    "github_24h": {"growth_24h": 0.35, "growth_7d": 0.25, "fork_growth_7d": 0.10, "activity": 0.15, "quality": 0.15},
    "github_weekly": {"growth_7d": 0.45, "growth_30d": 0.20, "activity": 0.20, "quality": 0.15},
    "github_rising": {"growth_24h": 0.40, "growth_7d": 0.30, "fork_growth_7d": 0.10, "quality": 0.20},
    # Star total is a scale metric, not a growth metric; kept as its own transparent board.
    "github_stars": {"popularity": 0.70, "fork_scale": 0.15, "quality": 0.15},
}


def _score_projects(projects: list[Project], weights: dict[str, float]) -> list[RankedProject]:
    """Missing metrics are dropped and remaining weights renormalised (RANKING_ALGORITHM.md §1)."""
    if not projects:
        return []
    metric_values: dict[str, list[float | None]] = {
        "growth_24h": [p.stars_delta_24h if p.stars_delta_24h is not None else None for p in projects],
        "growth_7d": [p.stars_delta_7d if p.stars_delta_7d is not None else None for p in projects],
        "growth_30d": [p.stars_delta_30d for p in projects],
        "fork_growth_7d": [max(p.forks, 0) for p in projects],
        "activity": [p.activity_points for p in projects],
        "quality": [p.quality_points for p in projects],
        "popularity": [p.stars for p in projects],
        "fork_scale": [p.forks for p in projects],
    }
    pct: dict[str, list[float]] = {}
    for key, values in metric_values.items():
        present = [v for v in values if v is not None]
        if len(present) < 2:
            pct[key] = [50.0] * len(projects) if present else [0.0] * len(projects)
            continue
        ranked = percentile_rank([log1p_safe(v) if v is not None else 0.0 for v in values])
        pct[key] = ranked

    out: list[RankedProject] = []
    for idx, project in enumerate(projects):
        total = 0.0
        used_weight = 0.0
        breakdown: dict[str, float] = {}
        for key, weight in weights.items():
            value = pct[key][idx]
            breakdown[key] = value
            total += value * weight
            used_weight += weight
        final = total / used_weight if used_weight else 0.0
        out.append(RankedProject(project=project, score=round(final, 2), breakdown=breakdown))
    out.sort(key=lambda r: (-r.score, -r.project.stars, r.project.slug))
    return out


def compute_rankings(db: Session, now: datetime | None = None) -> dict[str, int]:
    """Rebuild every ranking snapshot from current DB state. Idempotent per window."""
    now = now or datetime.now(UTC)
    window_start = now - timedelta(hours=24)

    projects = (
        db.execute(select(Project).where(Project.content_status == "published", Project.archived.is_(False)))
        .scalars()
        .all()
    )
    definitions = {d.key: d for d in db.execute(select(RankingDefinition)).scalars().all()}
    written: dict[str, int] = {}

    plans = [
        ("github_24h", "GitHub 24 小时热度榜", WEIGHTS["github_24h"], projects, window_start, now),
        ("github_weekly", "GitHub 周榜", WEIGHTS["github_weekly"], projects, now - timedelta(days=7), now),
        ("github_rising", "GitHub 新星榜", WEIGHTS["github_rising"], _rising_candidates(projects, now), window_start, now),
        ("github_stars", "Star 总榜", WEIGHTS["github_stars"], projects, window_start, now),
    ]
    for key, name, weights, candidates, w_start, w_end in plans:
        definition = definitions.get(key)
        if definition is None:
            description = (
                "按公开 Star 规模排序的规模榜，反映关注度积累，不代表质量或能力。"
                if key == "github_stars"
                else None
            )
            definition = RankingDefinition(
                key=key, name=name, entity_type="project", window_key=key.split("_")[-1],
                methodology_version=METHODOLOGY_VERSION, weights=weights, description=description, enabled=True,
            )
            db.add(definition)
            db.flush()
            definitions[key] = definition
        db.query(RankingEntry).filter(RankingEntry.ranking_id == definition.id).delete()
        ranked = _score_projects(candidates, weights)[:20]
        for rank, item in enumerate(ranked, start=1):
            db.add(
                RankingEntry(
                    ranking_id=definition.id,
                    entity_type="project",
                    entity_id=item.project.id,
                    rank=rank,
                    score=item.score,
                    score_breakdown=item.breakdown,
                    window_start=w_start,
                    window_end=w_end,
                    calculated_at=now,
                    methodology_version=METHODOLOGY_VERSION,
                )
            )
        written[key] = len(ranked)

    written.update(_compute_agent_rankings(db, definitions, now))
    written.update(_compute_model_rankings(db, definitions, now))
    db.commit()
    return written


def _rising_candidates(projects: list[Project], now: datetime) -> list[Project]:
    cutoff = now - timedelta(days=30)
    out = []
    for p in projects:
        first_seen = p.first_seen_at
        if first_seen is not None and first_seen.tzinfo is None:
            first_seen = first_seen.replace(tzinfo=UTC)
        is_new = first_seen is not None and first_seen >= cutoff
        if is_new or p.stars < 5000:
            out.append(p)
    return out


def _compute_agent_rankings(db: Session, definitions: dict[str, RankingDefinition], now: datetime) -> dict[str, int]:
    key = "agent_attention"
    definition = definitions.get(key)
    if definition is None:
        definition = RankingDefinition(
            key=key,
            name="AI Agent 社区关注榜",
            entity_type="agent",
            window_key="attention",
            methodology_version=METHODOLOGY_VERSION,
            weights={"heat": 1.0},
            description="基于 GitHub Star 与维护活跃度的社区关注度，不代表 Agent 能力。",
            enabled=True,
        )
        db.add(definition)
        db.flush()
        definitions[key] = definition
    db.query(RankingEntry).filter(RankingEntry.ranking_id == definition.id).delete()
    agents = db.execute(select(Agent).where(Agent.status == "published")).scalars().all()
    if not agents:
        return {key: 0}
    scores = percentile_rank([log1p_safe(a.stars) for a in agents])
    ordered = sorted(zip(agents, scores, strict=True), key=lambda pair: -pair[1])
    for rank, (agent, score) in enumerate(ordered, start=1):
        db.add(
            RankingEntry(
                ranking_id=definition.id,
                entity_type="agent",
                entity_id=agent.id,
                rank=rank,
                score=score,
                score_breakdown={"attention": score},
                window_start=now - timedelta(days=7),
                window_end=now,
                calculated_at=now,
                methodology_version=METHODOLOGY_VERSION,
            )
        )
    return {key: len(ordered)}


def _compute_model_rankings(db: Session, definitions: dict[str, RankingDefinition], now: datetime) -> dict[str, int]:
    key = "model_observation"
    definition = definitions.get(key)
    if definition is None:
        definition = RankingDefinition(
            key=key,
            name="TECH RADAR 模型观察指数",
            entity_type="model",
            window_key="observation",
            methodology_version=METHODOLOGY_VERSION,
            weights={"hf_likes": 0.5, "hf_downloads": 0.5},
            description="基于 Hugging Face 公开点赞与下载量的观察指数，不是能力排名，也不跨 benchmark 混合。",
            enabled=True,
        )
        db.add(definition)
        db.flush()
        definitions[key] = definition
    db.query(RankingEntry).filter(RankingEntry.ranking_id == definition.id).delete()
    models = db.execute(select(AIModel).where(AIModel.content_status == "published")).scalars().all()
    if not models:
        return {key: 0}
    likes = percentile_rank([log1p_safe(m.likes or 0) for m in models])
    downloads = percentile_rank([log1p_safe(m.downloads or 0) for m in models])
    scored = []
    for model, like_pct, dl_pct in zip(models, likes, downloads, strict=True):
        score = round(like_pct * 0.5 + dl_pct * 0.5, 2)
        scored.append((model, score, like_pct, dl_pct))
    scored.sort(key=lambda row: -row[1])
    for rank, (model, score, like_pct, dl_pct) in enumerate(scored, start=1):
        db.add(
            RankingEntry(
                ranking_id=definition.id,
                entity_type="model",
                entity_id=model.id,
                rank=rank,
                score=score,
                score_breakdown={"hf_likes": like_pct, "hf_downloads": dl_pct},
                window_start=now - timedelta(days=7),
                window_end=now,
                calculated_at=now,
                methodology_version=METHODOLOGY_VERSION,
            )
        )
    return {key: len(scored)}
