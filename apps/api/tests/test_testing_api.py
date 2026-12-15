"""Unit tests for the /testing channel contract.

No database is needed: the publishing gates are pure functions, the vocabulary
checks are pure, and the route assertions read FastAPI's route table. The few
end-to-end tests skip themselves when DATABASE_URL is absent.
"""

from __future__ import annotations

import os
from datetime import date, timedelta

import pytest
from fastapi import FastAPI

from app.api import admin_testing
from app.api import testing as public_testing
from app.core.errors import AppError
from app.core.security import require_admin
from app.main import app as main_app
from app.services import testing as service
from app.services.testing_taxonomy import DEPLOYMENTS, PRICING_MODELS, VERDICTS

DATABASE_URL = os.environ.get("DATABASE_URL")
requires_db = pytest.mark.skipif(not DATABASE_URL, reason="needs DATABASE_URL")

VALID_SUMMARY = "面向测试工程师的示例工具，覆盖需求分析到回归验证的完整流程，适合团队在真实项目中评估可用性与交付成本。"
VALID_BODY = "测" * 300


def valid_tool(**overrides) -> dict:
    tool = {
        "summary_zh": VALID_SUMMARY,
        "description_md_zh": VALID_BODY,
        "pros": ["优点一", "优点二", "优点三"],
        "cons": ["缺点一", "缺点二", "缺点三"],
        "best_for": ["回归测试"],
        "not_for": ["一次性脚本"],
        "pricing_model": "paid",
        "price_note": "按团队席位收费，需询价",
        "deployment": "saas",
        "last_verified_at": date.today(),
        "website_url": "https://example.com",
        "category_key": "ui_automation",
        "verdict": "worth_trying",
        "editor_score": 80.0,
    }
    tool.update(overrides)
    return tool


def test_valid_tool_passes_every_publish_gate():
    assert service.tool_publish_problems(valid_tool()) == []


@pytest.mark.parametrize(
    ("field_override", "field"),
    [
        ({"summary_zh": "太短"}, "summary_zh"),
        ({"summary_zh": "长" * 201}, "summary_zh"),
        ({"description_md_zh": "中" * 299}, "description_md_zh"),
        ({"description_md_zh": "这是英文描述，没有足够的中文字符。"}, "description_md_zh"),
        ({"pros": ["只有一条", "只有两条"]}, "pros"),
        ({"cons": []}, "cons"),
        ({"best_for": []}, "best_for"),
        ({"not_for": []}, "not_for"),
        ({"pricing_model": "unknown"}, "pricing_model"),
        ({"pricing_model": "cheap"}, "pricing_model"),
        ({"price_note": "  "}, "price_note"),
        ({"deployment": "unknown"}, "deployment"),
        ({"last_verified_at": date.today() - timedelta(days=91)}, "last_verified_at"),
        ({"last_verified_at": None}, "last_verified_at"),
        ({"last_verified_at": date.today() + timedelta(days=1)}, "last_verified_at"),
        ({"website_url": "http://example.com"}, "website_url"),
        ({"website_url": ""}, "website_url"),
        ({"verdict": "must_have"}, "verdict"),
        ({"category_key": "made_up"}, "category_key"),
        ({"editor_score": 101}, "editor_score"),
        ({"editor_score": -1}, "editor_score"),
    ],
)
def test_tool_publish_gate_names_the_blocking_field(field_override, field):
    problems = service.tool_publish_problems(valid_tool(**field_override))
    assert any(problem.startswith(field) for problem in problems), problems


def test_tool_publish_gate_lists_every_missing_field():
    tool = valid_tool(summary_zh="太短", pros=[], pricing_model="unknown", website_url="http://x.test")
    with pytest.raises(AppError) as info:
        service.ensure_tool_publishable(tool)
    exc = info.value
    assert exc.code == "TOOL_NOT_READY"
    assert exc.status_code == 422
    for field in ("summary_zh", "pros", "pricing_model", "website_url"):
        assert field in exc.message
        assert any(problem.startswith(field) for problem in exc.details)


def test_editor_score_accepts_the_boundaries():
    assert service.tool_publish_problems(valid_tool(editor_score=0)) == []
    assert service.tool_publish_problems(valid_tool(editor_score=100)) == []
    assert service.tool_publish_problems(valid_tool(editor_score=None)) == []


def test_review_publish_requires_800_cjk_characters():
    assert service.review_publish_problems({"body_md": "中" * 800, "verdict": "worth_trying"}) == []
    problems = service.review_publish_problems({"body_md": "中" * 799, "verdict": "worth_trying"})
    assert any(problem.startswith("body_md") for problem in problems)

    with pytest.raises(AppError) as info:
        service.ensure_review_publishable({"body_md": "english only body", "verdict": "worth_trying"})
    assert info.value.code == "REVIEW_NOT_READY"
    assert info.value.status_code == 422
    assert "body_md" in info.value.message


@pytest.mark.parametrize(
    ("field", "value", "allowed"),
    [
        ("pricing_model", "cheap", PRICING_MODELS),
        ("deployment", "cloud", DEPLOYMENTS),
        ("verdict", "great", VERDICTS),
        ("category_key", "made_up", ("ui_automation", "api_testing")),
    ],
)
def test_unknown_enum_values_are_rejected(field, value, allowed):
    with pytest.raises(AppError) as info:
        service.validate_enum(field, value, allowed)
    assert info.value.code == "VALIDATION_ERROR"
    assert info.value.status_code == 422
    assert info.value.details[0]["field"] == field

    service.validate_enum(field, None, allowed)
    service.validate_enum(field, allowed[0], allowed)


@pytest.mark.parametrize("slug", ["playwright-mcp", "k6", "browser-use", "a1"])
def test_slug_accepts_lowercase_hyphen_form(slug):
    service.validate_slug(slug)


@pytest.mark.parametrize("slug", ["Playwright MCP", "Upper", "under_score", "", "trailing-", "-leading", "a" * 181])
def test_slug_rejects_anything_but_lowercase_hyphen_form(slug):
    with pytest.raises(AppError) as info:
        service.validate_slug(slug)
    assert info.value.code == "VALIDATION_ERROR"
    assert info.value.status_code == 422


@pytest.mark.parametrize("score", [0, 0.0, 59.5, 80, 100, 100.0, None])
def test_editor_score_accepts_0_to_100(score):
    service.validate_editor_score(score)


@pytest.mark.parametrize("score", [-0.1, 100.1, 101, "abc"])
def test_editor_score_rejects_out_of_range(score):
    with pytest.raises(AppError) as info:
        service.validate_editor_score(score)
    assert info.value.code == "VALIDATION_ERROR"
    assert info.value.status_code == 422


def _route_pairs(router) -> set[tuple[str, str]]:
    pairs: set[tuple[str, str]] = set()
    for route in router.routes:
        for method in route.methods or ():
            if method in {"GET", "POST", "PATCH", "PUT", "DELETE"}:
                pairs.add((method, route.path))
    return pairs


def test_public_router_exposes_the_documented_paths():
    assert _route_pairs(public_testing.router) == {
        ("GET", "/overview"),
        ("GET", "/categories"),
        ("GET", "/tools"),
        ("GET", "/tools/{slug}"),
        ("GET", "/reviews"),
        ("GET", "/reviews/{slug}"),
    }


def test_admin_router_exposes_the_documented_paths():
    assert _route_pairs(admin_testing.router) == {
        ("GET", "/tools"),
        ("POST", "/tools"),
        ("GET", "/tools/{tool_id}"),
        ("PATCH", "/tools/{tool_id}"),
        ("POST", "/tools/{tool_id}/publish"),
        ("POST", "/tools/{tool_id}/archive"),
        ("POST", "/tools/{tool_id}/verify"),
        ("GET", "/reviews"),
        ("POST", "/reviews"),
        ("PATCH", "/reviews/{review_id}"),
        ("POST", "/reviews/{review_id}/publish"),
    }


def test_routers_mount_at_the_documented_prefixes():
    mounted = FastAPI()
    mounted.include_router(public_testing.router, prefix="/api/v1/testing")
    mounted.include_router(admin_testing.router, prefix="/api/v1/admin/testing")
    paths = {route.path for route in mounted.routes}
    for path in (
        "/api/v1/testing/overview",
        "/api/v1/testing/categories",
        "/api/v1/testing/tools",
        "/api/v1/testing/tools/{slug}",
        "/api/v1/testing/reviews",
        "/api/v1/testing/reviews/{slug}",
        "/api/v1/admin/testing/tools",
        "/api/v1/admin/testing/tools/{tool_id}/publish",
        "/api/v1/admin/testing/reviews/{review_id}/publish",
    ):
        assert path in paths


def test_every_admin_route_requires_an_admin_session():
    for route in admin_testing.router.routes:
        calls = {dependency.call for dependency in route.dependant.dependencies}
        assert require_admin in calls, route.path


MAIN_MOUNTED = any(getattr(route, "path", "") == "/api/v1/testing/overview" for route in main_app.routes)


@pytest.mark.skipif(not MAIN_MOUNTED, reason="integrator mounts the testing routers in app/main.py")
def test_main_app_mounts_testing_routes():
    paths = {route.path for route in main_app.routes}
    assert "/api/v1/testing/overview" in paths
    assert "/api/v1/testing/tools/{slug}" in paths
    assert "/api/v1/admin/testing/tools/{tool_id}" in paths


@requires_db
def test_overview_returns_published_counts_and_an_empty_daily_list():
    from fastapi.testclient import TestClient

    with TestClient(main_app) as client:
        response = client.get("/api/v1/testing/overview")
    assert response.status_code == 200
    data = response.json()["data"]
    assert set(data) == {
        "total_tools",
        "total_reviews",
        "last_verified_at",
        "featured",
        "categories",
        "latest_reviews",
        "daily_items",
        "subscribe",
    }
    assert data["daily_items"] == []
    assert data["subscribe"]["subscriber_count"] == 0
    assert len(data["categories"]) == 10


@requires_db
def test_draft_tool_detail_is_not_public():
    from fastapi.testclient import TestClient

    with TestClient(main_app) as client:
        response = client.get("/api/v1/testing/tools/definitely-not-a-published-slug")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_published_fixture_carries_the_whole_channel():
    # A fresh deploy only had the skeleton seed, so /testing was empty until
    # someone filled every row by hand. This fixture is what `import-testing`
    # loads; it must stay complete and published.
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    payload = json.loads((root / "docs/seed/testing_channel_published.json").read_text(encoding="utf-8"))
    assert len(payload["tools"]) == 30
    assert len(payload["reviews"]) == 5
    assert all(t["status"] == "published" for t in payload["tools"])
    assert all(r["status"] == "published" for r in payload["reviews"])
    assert all(t["editor_score"] is not None and t["verdict"] for t in payload["tools"])


def test_seed_path_walks_parents_without_indexing_past_root(tmp_path):
    # In the api image the module lives at /srv/app/cli.py, so a fixed
    # parents[3] raised IndexError before any seed command could run.
    from app.cli import _seed_path

    assert _seed_path("docs/seed/testing_channel_published.json").exists()
    assert _seed_path(str(tmp_path / "missing.json")).name == "missing.json"


@requires_db
def test_sitemap_omits_unfinished_channel_when_flag_off(monkeypatch):
    from app.core.config import settings
    from app.db.session import SessionLocal
    from app.services.sitemap import build_sitemap

    monkeypatch.setattr(settings, "feature_testing_channel", False)
    db = SessionLocal()
    try:
        xml = build_sitemap(db)
    finally:
        db.close()
    assert "/testing/tools" not in xml
    assert "/subscribe" not in xml
    assert "/rankings" in xml
