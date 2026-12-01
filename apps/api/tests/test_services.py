from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.services.normalization import canonicalize_url, classify, slug_for_repo
from app.services.ranking import percentile_rank


def test_canonicalize_strips_tracking_and_trailing_slash():
    url = "https://www.GitHub.com/owner/repo/?utm_source=x&ref=abc#readme"
    assert canonicalize_url(url) == "https://github.com/owner/repo"


def test_canonicalize_keeps_meaningful_query_sorted():
    assert canonicalize_url("https://example.com/a?b=2&a=1") == "https://example.com/a?a=1&b=2"


def test_slug_is_stable_and_unique_per_repo():
    assert slug_for_repo("VueJS/core") == "vuejs--core"
    assert slug_for_repo("vuejs/Core") == "vuejs--core"
    assert slug_for_repo("a/b") != slug_for_repo("a/c")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("An agentic framework for multi-agent workflows", "ai_agent"),
        ("pytest plugin for ui automation testing", "testing"),
        ("A kubernetes observability gateway", "infrastructure"),
        ("LLM inference engine for llama and qwen", "llm"),
    ],
)
def test_classification_rules(text, expected):
    assert classify(text) == expected


def test_percentile_rank_handles_ties_and_single_value():
    assert percentile_rank([1]) == [100.0]
    ranks = percentile_rank([10, 10, 20])
    assert ranks[0] == ranks[1] < ranks[2]
    assert ranks[2] == 100.0


def test_percentile_rank_is_order_preserving():
    values = [5, 100, 1, 50]
    ranks = percentile_rank(values)
    ordered = [v for _, v in sorted(zip(ranks, values, strict=False))]
    assert ordered == sorted(values)


def test_ranking_missing_metrics_are_renormalised():
    from app.db.models import Project
    from app.services.ranking import _score_projects

    now = datetime.now(UTC)
    projects = [
        Project(
            full_name="a/one",
            slug="a--one",
            name="one",
            owner="a",
            repository_url="https://github.com/a/one",
            stars=1000,
            forks=10,
            stars_delta_24h=0,
            stars_delta_7d=0,
            stars_delta_30d=0,
            activity_points=100,
            quality_points=100,
            first_seen_at=now - timedelta(days=1),
        ),
        Project(
            full_name="a/two",
            slug="a--two",
            name="two",
            owner="a",
            repository_url="https://github.com/a/two",
            stars=500,
            forks=5,
            stars_delta_24h=0,
            stars_delta_7d=0,
            stars_delta_30d=0,
            activity_points=40,
            quality_points=40,
            first_seen_at=now - timedelta(days=1),
        ),
    ]
    ranked = _score_projects(projects, {"growth_24h": 0.5, "activity": 0.5})
    assert len(ranked) == 2
    assert ranked[0].score >= ranked[1].score
    assert set(ranked[0].breakdown) == {"growth_24h", "activity"}


def test_ai_output_validation_rejects_unknown_labels_and_bad_urls():
    from app.services.ai import validate_output

    payload = {"repository_url": "https://github.com/a/b", "homepage_url": None}
    out = validate_output(
        {
            "title_zh": "t",
            "summary": "s",
            "recommendation": {"label": "best_model_ever", "confidence": 0.9},
            "claims": [
                {"claim": "ok", "evidence_url": "https://github.com/a/b", "evidence_excerpt": "x"},
                {"claim": "bad", "evidence_url": "javascript:alert(1)", "evidence_excerpt": "y"},
            ],
            "categories": [{"key": "not_a_category", "confidence": 0.9}, {"key": "testing", "confidence": 0.7}],
        },
        payload,
    )
    assert out["recommendation_label"] == "needs_review"
    assert [c["source_url"] for c in out["claims"]] == ["https://github.com/a/b"]
    assert out["categories"] == [{"key": "testing", "confidence": 0.7}]
