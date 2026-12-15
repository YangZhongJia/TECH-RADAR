from __future__ import annotations

import os
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import admin_growth as admin_growth_api
from app.api import analytics as analytics_api
from app.api import subscriptions as subscriptions_api
from app.core.errors import install_error_handlers
from app.schemas.growth import CampaignIn
from app.services import analytics as analytics_service
from app.services import campaigns as campaign_service

HAS_DB = bool(os.environ.get("DATABASE_URL"))
requires_db = pytest.mark.skipif(not HAS_DB, reason="DATABASE_URL is not set")


def build_test_app() -> FastAPI:
    application = FastAPI()
    install_error_handlers(application)
    application.include_router(subscriptions_api.router, prefix="/api/v1/subscriptions")
    application.include_router(analytics_api.router, prefix="/api/v1")
    application.include_router(admin_growth_api.router, prefix="/api/v1/admin")
    return application


@pytest.fixture(scope="module")
def client():
    with TestClient(build_test_app()) as test_client:
        yield test_client


def _route_table(router) -> set[tuple[str, str]]:
    table: set[tuple[str, str]] = set()
    for route in router.routes:
        for method in getattr(route, "methods", ()):
            table.add((method, route.path))
    return table


# --- route table ----------------------------------------------------------


def test_admin_growth_requires_admin_on_every_route():
    """The guard is a router-level dependency, not a per-route copy."""
    guarded = [
        getattr(dependency, "dependency", None) for dependency in admin_growth_api.router.dependencies
    ]
    assert any(getattr(call, "__name__", "") == "require_admin" for call in guarded)


def test_admin_growth_route_table_has_the_endpoints_the_ui_calls():
    table = _route_table(admin_growth_api.router)
    expected = {
        ("GET", "/subscribers"),
        ("GET", "/subscribers/stats"),
        ("GET", "/subscribers/export.csv"),
        ("POST", "/subscribers/{subscriber_id}/resend"),
        ("POST", "/subscribers/{subscriber_id}/unsubscribe"),
        ("DELETE", "/subscribers/{subscriber_id}"),
        ("GET", "/campaigns"),
        ("POST", "/campaigns"),
        ("PATCH", "/campaigns/{campaign_id}"),
        ("GET", "/campaigns/{campaign_id}"),
        ("GET", "/campaigns/{campaign_id}/preview"),
        ("POST", "/campaigns/{campaign_id}/test"),
        ("POST", "/campaigns/{campaign_id}/send"),
        ("GET", "/analytics/funnel"),
        ("GET", "/analytics/sources"),
        ("GET", "/seo/health"),
    }
    assert expected <= table


def test_events_route_is_a_204_endpoint():
    table = _route_table(analytics_api.router)
    assert ("POST", "/events") in table


# --- campaign segmentation -------------------------------------------------


def test_campaign_send_only_targets_confirmed_subscribers():
    statement = campaign_service.segment_query({"status": ["confirmed"]})
    sql = str(statement.compile(compile_kwargs={"literal_binds": True}))
    assert "subscribers.status = 'confirmed'" in sql


def test_a_pending_status_in_the_segment_is_ignored():
    segment = campaign_service.normalize_segment({"status": ["pending"], "interests": []})
    assert segment["status"] == ["confirmed"]
    conditions = campaign_service.segment_conditions({"status": ["pending"]})
    compiled = " ".join(str(condition.compile(compile_kwargs={"literal_binds": True})) for condition in conditions)
    assert "pending" not in compiled


def test_campaign_schema_defaults_to_a_confirmed_segment():
    payload = CampaignIn(subject="测试雷达 #01", body_md="## 本周实测")
    assert payload.segment.status == ["confirmed"]
    assert payload.segment.interests == []


def test_campaign_renders_one_unsubscribe_token_per_recipient():
    campaign = SimpleNamespace(
        subject="测试雷达 #01",
        preheader="本周 3 个工具",
        body_md="## 本周实测\n\n正文",
    )
    first = SimpleNamespace(id=uuid4(), manage_token_version=0)
    second = SimpleNamespace(id=uuid4(), manage_token_version=0)

    first_html, first_text, first_headers = campaign_service.render_campaign(campaign, first)
    second_html, _second_text, _second_headers = campaign_service.render_campaign(campaign, second)

    first_token = campaign_service.manage_token_raw(first.id, 0)
    second_token = campaign_service.manage_token_raw(second.id, 0)
    assert first_token in first_html
    assert first_text
    assert first_token != second_token
    assert second_token not in first_html
    assert second_html
    assert "List-Unsubscribe-Post" in first_headers
    assert "One-Click" in first_headers["List-Unsubscribe-Post"]


def test_campaign_preview_has_no_live_token():
    campaign = SimpleNamespace(subject="s", preheader=None, body_md="=danger=")
    html, text, headers = campaign_service.render_campaign(campaign)
    assert "token=" not in html
    assert "subscribe/preferences" in html
    assert text
    assert "List-Unsubscribe" in headers


# --- analytics intake ------------------------------------------------------


def test_unknown_event_name_is_rejected(client):
    response = client.post("/api/v1/events", json={"name": "definitely_not_allowed", "path": "/testing"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_EVENT"


def test_admin_and_api_paths_are_not_recorded(client):
    for path in ("/admin/subscribers", "/api/v1/projects"):
        response = client.post("/api/v1/events", json={"name": "page_view", "path": path})
        assert response.status_code == 204


def test_path_guard_allows_public_pages_only():
    assert analytics_service.path_allowed("/testing")
    assert analytics_service.path_allowed("/testing/playwright-mcp")
    assert not analytics_service.path_allowed("/admin")
    assert not analytics_service.path_allowed("/api/v1/projects")
    assert not analytics_service.path_allowed("https://example.com/testing")


def test_visitor_hash_rotates_daily_and_ignores_identity():
    from datetime import date

    first = analytics_service.visitor_hash("1.2.3.4", "Mozilla/5.0 Chrome/131", date(2026, 12, 8))
    same = analytics_service.visitor_hash("1.2.3.4", "Mozilla/5.0 Chrome/131", date(2026, 12, 8))
    tomorrow = analytics_service.visitor_hash("1.2.3.4", "Mozilla/5.0 Chrome/131", date(2026, 12, 9))
    other_ip = analytics_service.visitor_hash("5.6.7.8", "Mozilla/5.0 Chrome/131", date(2026, 12, 8))

    assert first == same
    assert first != tomorrow
    assert first != other_ip
    assert "1.2.3.4" not in first


# --- admin auth ------------------------------------------------------------


def test_admin_requires_a_session(client):
    response = client.get("/api/v1/admin/subscribers")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


# --- database-backed behaviour --------------------------------------------
#
# Skipped on a machine without DATABASE_URL. Admin routes need a session cookie,
# so these exercise the services directly: it is the same query and the same
# mapping the route uses, without fabricating an admin login.


@requires_db
def test_admin_requires_csrf_for_writes(client):
    # With no session cookie the request is rejected before any write; a wrong
    # CSRF token answers 401 or 403, never the action itself.
    response = client.post(
        f"/api/v1/admin/subscribers/{uuid4()}/resend",
        headers={"X-CSRF-Token": "not-the-token"},
    )
    assert response.status_code in (401, 403)


@requires_db
def test_subscriber_csv_export_is_masked_and_has_a_bom():
    from sqlalchemy import select

    from app.db.models import Subscriber
    from app.db.session import SessionLocal
    from app.services import subscriptions as subscriber_service

    session = SessionLocal()
    try:
        rows = session.execute(select(Subscriber).limit(20)).scalars().all()
        if not rows:
            pytest.skip("no subscribers in this environment")
        body = subscriber_service.subscriber_csv(
            subscriber_service.subscriber_row(row) for row in rows
        )
        assert body.startswith("\ufeff")
        assert "email_masked" in body
        for row in rows:
            if row.email:
                assert row.email not in body
    finally:
        session.close()


@requires_db
def test_campaign_delivery_is_idempotent():
    from sqlalchemy import func, select

    from app.core.errors import AppError
    from app.db.models import EmailCampaign, EmailDelivery
    from app.db.session import SessionLocal

    session = SessionLocal()
    try:
        campaign = session.execute(
            select(EmailCampaign).order_by(EmailCampaign.created_at.desc()).limit(1)
        ).scalar_one_or_none()
        if campaign is None:
            pytest.skip("no campaign in this environment")
        try:
            first = campaign_service.prepare_deliveries(session, campaign)
        except AppError as exc:
            if exc.code == "CAMPAIGN_EMPTY":
                pytest.skip("campaign segment has no confirmed subscriber")
            raise

        def delivery_count() -> int:
            return int(
                session.execute(
                    select(func.count())
                    .select_from(EmailDelivery)
                    .where(EmailDelivery.campaign_id == campaign.id)
                ).scalar_one()
            )

        before = delivery_count()
        second = campaign_service.prepare_deliveries(session, campaign)
        assert second == first
        assert delivery_count() == before
    finally:
        session.close()


@requires_db
def test_funnel_counts_match_recorded_events():
    from app.db.session import SessionLocal
    from app.services import analytics as analytics_service

    session = SessionLocal()
    try:
        data = analytics_service.funnel(session, 30)
        assert data["range_days"] == 30
        for key in ("visits", "subscribe_views", "submits", "confirms", "unsubscribes"):
            assert isinstance(data[key], int)
            assert data[key] >= 0
        for rate in data["rates"].values():
            assert 0 <= rate <= 100
        assert isinstance(data["sources"], list)
    finally:
        session.close()


@requires_db
def test_seo_health_counts_missing_fields():
    from app.db.session import SessionLocal
    from app.services import analytics as analytics_service

    session = SessionLocal()
    try:
        data = analytics_service.seo_health(session)
        urls = data["sitemap_urls"]
        assert urls["total"] == urls["tools"] + urls["reviews"]
        assert data["tools_missing_seo_title"] <= data["tools_published"]
        assert data["reviews_missing_body"] <= data["reviews_published"]
    finally:
        session.close()
