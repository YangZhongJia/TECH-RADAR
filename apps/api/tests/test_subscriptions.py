from __future__ import annotations

import os
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import admin_growth as admin_growth_api
from app.api import analytics as analytics_api
from app.api import subscriptions as subscriptions_api
from app.core.errors import install_error_handlers
from app.services import campaigns as campaign_service
from app.services import email as email_service
from app.services import subscriptions as service

HAS_DB = bool(os.environ.get("DATABASE_URL"))
requires_db = pytest.mark.skipif(not HAS_DB, reason="DATABASE_URL is not set")


def build_test_app() -> FastAPI:
    """Mount the routers without `app.main`, which the integrator owns.

    This keeps the route contract testable before the routers are wired in, and
    after -- the paths are the same ones the public prefix produces.
    """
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


# --- email masking --------------------------------------------------------


def test_mask_email_keeps_one_character_and_the_domain():
    masked = email_service.mask_email("reader@example.com")
    assert masked == "r***@example.com"
    assert "reader" not in masked


def test_mask_email_handles_edge_values():
    assert email_service.mask_email(None) == ""
    assert email_service.mask_email("") == ""
    assert email_service.mask_email("a@b.co") == "a***@b.co"
    assert email_service.mask_email("no-at-sign") == "***"
    assert email_service.mask_email("trailing@") == "***"


# --- tokens ---------------------------------------------------------------


def test_manage_token_is_deterministic_and_version_scoped():
    subscriber_id = uuid4()
    raw = service.manage_token_raw(subscriber_id, 3)

    assert raw == service.manage_token_raw(subscriber_id, 3)
    assert raw != service.manage_token_raw(subscriber_id, 4)
    assert raw != service.manage_token_raw(uuid4(), 3)
    assert "=" not in raw
    assert set(raw) <= set(
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
    )


def test_manage_token_hash_is_not_the_raw_token():
    subscriber_id = uuid4()
    raw = service.manage_token_raw(subscriber_id, 0)
    digest = service.manage_token_hash(subscriber_id, 0)

    assert digest == service.sha256_token(raw)
    assert digest != raw
    assert raw not in digest


def test_manage_token_is_invalidated_by_a_version_bump():
    subscriber_id = uuid4()
    raw = service.manage_token_raw(subscriber_id, 0)
    stored = service.manage_token_hash(subscriber_id, 0)

    assert service.manage_token_valid(stored, subscriber_id, 0, raw) is True
    # A re-subscription or an unsubscribe bumps the version; the link in the
    # reader's mailbox must stop working immediately.
    assert service.manage_token_valid(stored, subscriber_id, 1, raw) is False
    assert service.manage_token_valid(None, subscriber_id, 0, raw) is False
    assert service.manage_token_valid(stored, subscriber_id, 0, "") is False


def test_confirm_token_hash_is_sha256():
    raw = "raw-token-value"
    assert service.sha256_token(raw) == service.sha256_token(raw)
    assert service.sha256_token(raw) != raw


def test_email_hash_is_stable_and_case_insensitive():
    first = service.email_hash(" Reader@Example.com ")
    assert first == service.email_hash("reader@example.com")
    assert len(first) == 64
    assert "reader" not in first


def test_email_validation_is_pragmatic():
    assert service.is_valid_email("reader@example.com")
    assert service.is_valid_email(" Reader+tag@Example.COM ")
    assert not service.is_valid_email("nope")
    assert not service.is_valid_email("no@dot")
    assert not service.is_valid_email("a b@example.com")
    assert not service.is_valid_email("x" * 400 + "@example.com")


# --- CSV ------------------------------------------------------------------


def test_subscriber_csv_has_bom_and_masked_only():
    body = service.subscriber_csv([service.subscriber_row(_FakeSubscriber())])
    assert body.startswith("\ufeff")
    assert "email_masked" in body
    assert "reader@example.com" not in body
    assert "r***@example.com" in body


def test_subscriber_csv_escapes_formula_prefixes():
    rows = [
        {
            "email_masked": "=cmd|' /C calc'!A0",
            "status": "+pending",
            "frequency": "-weekly",
            "interests": ["@evil"],
            "source": "@SUM(1)",
            "utm_source": "=1+1",
        }
    ]
    body = service.subscriber_csv(rows)
    for escaped in ("'=cmd|", "'+pending", "'-weekly", "'@SUM(1)", "'=1+1"):
        assert escaped in body
    assert "\n=cmd|" not in body
    assert ",=1+1" not in body


def test_csv_cell_leaves_ordinary_values_alone():
    assert service.csv_cell("reader") == "reader"
    assert service.csv_cell(None) == ""
    assert service.csv_cell(3) == "3"


class _FakeSubscriber:
    id = uuid4()
    email = "reader@example.com"
    status = "confirmed"
    frequency = "weekly"
    interests = ["ai_testing_tools"]
    source = "testing_hub"
    utm_source = "testerhome"
    utm_medium = "post"
    utm_campaign = "launch_list_202612"
    created_at = None
    confirmed_at = None
    last_sent_at = None


# --- segment --------------------------------------------------------------


def test_segment_forces_confirmed_and_drops_unknown_interests():
    segment = campaign_service.normalize_segment(
        {"status": ["pending"], "interests": ["ai_testing_tools", "no_such_interest"], "source": " x "}
    )
    assert segment == {"status": ["confirmed"], "interests": ["ai_testing_tools"], "source": "x"}


def test_segment_builder_only_targets_confirmed_subscribers():
    statement = campaign_service.segment_query(
        {"status": ["pending"], "interests": ["ai_testing_tools"], "source": "testerhome"}
    )
    sql = str(statement.compile(compile_kwargs={"literal_binds": True}))

    assert "subscribers.status = 'confirmed'" in sql
    assert "pending" not in sql
    assert "ai_testing_tools" in sql
    assert "testerhome" in sql
    assert "subscribers.email IS NOT NULL" in sql


def test_segment_builder_without_filters_is_still_confirmed_only():
    clauses = " ".join(
        str(condition.compile(compile_kwargs={"literal_binds": True}))
        for condition in campaign_service.segment_conditions({})
    )
    assert "subscribers.status = 'confirmed'" in clauses
    assert "interests" not in clauses
    assert "utm_source" not in clauses


# --- templates ------------------------------------------------------------


def test_confirmation_template_carries_the_link_and_ttl():
    html = email_service.render(
        "confirm.html", confirm_url="https://example.com/subscribe/confirm#token=abc", ttl_days=7
    )
    text = email_service.render("confirm.txt", confirm_url="https://example.com/subscribe/confirm#token=abc")
    assert "https://example.com/subscribe/confirm#token=abc" in html
    assert "7 天" in html
    assert "https://example.com/subscribe/confirm#token=abc" in text


def test_welcome_template_shows_manage_and_unsubscribe_links():
    html = email_service.render(
        "welcome.html",
        preferences_url="https://example.com/subscribe/preferences#token=m",
        unsubscribe_url="https://example.com/api/v1/subscriptions/unsubscribe?token=u",
    )
    assert "manage" not in html.lower() or "管理订阅偏好" in html
    assert "https://example.com/subscribe/preferences#token=m" in html
    assert "https://example.com/api/v1/subscriptions/unsubscribe?token=u" in html


def test_campaign_markdown_is_escaped_not_executed():
    rendered = email_service.render_markdown("<script>alert(1)</script>\n\nhttps://example.com")
    assert "<script>" not in rendered
    assert "&lt;script&gt;" in rendered


# --- routes ---------------------------------------------------------------


def _route_table(router) -> set[tuple[str, str]]:
    table: set[tuple[str, str]] = set()
    for route in router.routes:
        for method in getattr(route, "methods", ()):
            table.add((method, route.path))
    return table


def test_subscription_route_table():
    table = _route_table(subscriptions_api.router)
    expected = {
        ("POST", ""),
        ("POST", "/confirm"),
        ("POST", "/unsubscribe"),
        ("GET", "/status"),
        ("GET", "/preferences"),
        ("PATCH", "/preferences"),
        ("POST", "/resend"),
    }
    assert expected <= table


def test_admin_growth_route_table():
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


def test_error_envelope_and_request_id(client):
    response = client.post("/api/v1/subscriptions", json={"email": "not-an-email", "consent": True})
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "INVALID_EMAIL"
    assert response.headers["X-Request-ID"] == body["error"]["request_id"]


def test_subscribe_requires_consent(client, db):
    email = f"consent-{uuid4().hex[:8]}@example.com"
    response = client.post("/api/v1/subscriptions", json={"email": email})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "CONSENT_REQUIRED"
    from sqlalchemy import select

    from app.db.models import Subscriber

    # No row: a refused opt-in must not leave a pending address behind.
    assert db.execute(
        select(Subscriber).where(Subscriber.email_hash == service.email_hash(email))
    ).scalar_one_or_none() is None


def test_subscribe_requires_an_email(client):
    response = client.post("/api/v1/subscriptions", json={})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_one_click_unsubscribe_without_any_token_is_200(client):
    response = client.post("/api/v1/subscriptions/unsubscribe")
    assert response.status_code == 200
    assert response.json()["data"]["status"] == "unsubscribed"


def test_one_click_unsubscribe_accepts_form_encoded_one_click(client):
    response = client.post(
        "/api/v1/subscriptions/unsubscribe",
        content="List-Unsubscribe=One-Click",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert response.status_code == 200


def test_status_requires_the_header_token(client):
    response = client.get("/api/v1/subscriptions/status")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "TOKEN_INVALID"


# --- rate limits (no database) --------------------------------------------


def test_resend_is_limited_to_three_per_hour(monkeypatch):
    service.reset_rate_limits()
    token = "resend-test-token"
    for _ in range(service.RESEND_LIMIT_PER_HOUR):
        service.check_resend_rate(token)
    with pytest.raises(Exception) as excinfo:
        service.check_resend_rate(token)
    assert getattr(excinfo.value, "code", None) == "RATE_LIMITED"
    # A different token has its own allowance.
    service.check_resend_rate("another-token")
    service.reset_rate_limits()


def test_subscribe_rate_limit_is_per_ip_and_address(monkeypatch):
    service.reset_rate_limits()
    monkeypatch.setattr(service.settings, "rate_limit_subscribe_per_hour", 2)
    digest = service.email_hash("reader@example.com")
    service.check_subscribe_rate("1.2.3.4", digest)
    service.check_subscribe_rate("1.2.3.4", digest)
    with pytest.raises(Exception) as excinfo:
        service.check_subscribe_rate("1.2.3.4", digest)
    assert getattr(excinfo.value, "code", None) == "SUBSCRIBE_RATE_LIMITED"
    service.check_subscribe_rate("5.6.7.8", digest)
    service.reset_rate_limits()


# --- database-backed behaviour --------------------------------------------
#
# These need PostgreSQL and are skipped on a machine without DATABASE_URL, which
# is the normal developer shell. They are the real acceptance checks.


@pytest.fixture()
def db():
    from app.db.session import SessionLocal

    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def _purge(db, email: str) -> None:
    from sqlalchemy import delete

    from app.db.models import Subscriber

    digest = service.email_hash(email)
    db.execute(delete(Subscriber).where(Subscriber.email_hash == digest))
    db.commit()


@requires_db
def test_subscribe_is_idempotent_and_does_not_enumerate(client, db):
    email = f"Reader-{uuid4().hex[:8]}@Example.com"
    try:
        first = client.post("/api/v1/subscriptions", json={"email": email, "consent": True})
        second = client.post("/api/v1/subscriptions", json={"email": email, "consent": True})
        assert first.status_code == 202
        assert second.status_code == 202
        assert first.json()["data"] == second.json()["data"] == {"status": "accepted"}
        # The body is byte-identical, so the response cannot be used to probe.
        assert first.content.count(b"accepted") == 1

        from sqlalchemy import select

        from app.db.models import Subscriber

        rows = db.execute(
            select(Subscriber).where(Subscriber.email_hash == service.email_hash(email))
        ).scalars().all()
        assert len(rows) == 1
        assert rows[0].status == "pending"
        assert rows[0].email == email.lower()
    finally:
        _purge(db, email)


@requires_db
def test_confirmation_task_generates_a_rotating_token_after_commit(client, db):
    email = f"confirm-{uuid4().hex[:8]}@example.com"
    try:
        client.post("/api/v1/subscriptions", json={"email": email, "consent": True})
        from sqlalchemy import select

        from app.db.models import Subscriber

        subscriber = db.execute(
            select(Subscriber).where(Subscriber.email_hash == service.email_hash(email))
        ).scalar_one()
        assert subscriber.confirm_token_hash is None  # the request thread made none

        first_subject, first_html, _ = service.build_confirmation_email(db, subscriber)
        first_token = subscriber.confirm_token_hash
        assert first_token
        assert first_subject in first_html
        assert subscriber.confirm_expires_at is not None

        second_subject, second_html, _ = service.build_confirmation_email(db, subscriber)
        assert second_html != first_html
        assert subscriber.confirm_token_hash != first_token
        # Only the newest email's link can work.
        assert second_subject
    finally:
        _purge(db, email)


@requires_db
def test_confirm_token_works_once_then_is_invalid(client, db):
    email = f"once-{uuid4().hex[:8]}@example.com"
    try:
        client.post("/api/v1/subscriptions", json={"email": email, "consent": True})
        from sqlalchemy import select

        from app.db.models import Subscriber

        subscriber = db.execute(
            select(Subscriber).where(Subscriber.email_hash == service.email_hash(email))
        ).scalar_one()
        _subject, _html, _text = service.build_confirmation_email(db, subscriber)
        raw = _raw_from_last_email(_html)

        first = client.post("/api/v1/subscriptions/confirm", json={"token": raw})
        assert first.status_code == 200
        assert first.json()["data"]["status"] == "confirmed"

        db.expire_all()
        confirmed = client.post("/api/v1/subscriptions/confirm", json={"token": raw})
        assert confirmed.status_code == 404
        assert confirmed.json()["error"]["code"] == "TOKEN_INVALID"
    finally:
        _purge(db, email)


@requires_db
def test_expired_confirm_token_returns_410(client, db):
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import select

    from app.db.models import Subscriber

    email = f"expired-{uuid4().hex[:8]}@example.com"
    try:
        client.post("/api/v1/subscriptions", json={"email": email, "consent": True})
        subscriber = db.execute(
            select(Subscriber).where(Subscriber.email_hash == service.email_hash(email))
        ).scalar_one()
        _subject, html, _text = service.build_confirmation_email(db, subscriber)
        raw = _raw_from_last_email(html)

        subscriber.confirm_expires_at = datetime.now(UTC) - timedelta(hours=1)
        db.commit()

        response = client.post("/api/v1/subscriptions/confirm", json={"token": raw})
        assert response.status_code == 410
        assert response.json()["error"]["code"] == "TOKEN_EXPIRED"
    finally:
        _purge(db, email)


@requires_db
def test_resend_unknown_token_is_404(client):
    response = client.post("/api/v1/subscriptions/resend", json={"token": "definitely-not-a-token"})
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "TOKEN_INVALID"


@requires_db
def test_unsubscribe_through_confirm_token_is_idempotent(client, db):
    email = f"bye-{uuid4().hex[:8]}@example.com"
    try:
        client.post("/api/v1/subscriptions", json={"email": email, "consent": True})
        from sqlalchemy import select

        from app.db.models import Subscriber

        subscriber = db.execute(
            select(Subscriber).where(Subscriber.email_hash == service.email_hash(email))
        ).scalar_one()
        _subject, html, _text = service.build_confirmation_email(db, subscriber)
        raw = _raw_from_last_email(html)

        first = client.post("/api/v1/subscriptions/unsubscribe", json={"token": raw})
        second = client.post("/api/v1/subscriptions/unsubscribe", json={"token": raw})
        assert first.status_code == second.status_code == 200

        db.expire_all()
        assert db.get(Subscriber, subscriber.id).status == "unsubscribed"
    finally:
        _purge(db, email)


@requires_db
def test_preferences_can_be_updated_with_the_header_token(client, db):
    from sqlalchemy import select

    from app.db.models import Subscriber

    email = f"prefs-{uuid4().hex[:8]}@example.com"
    try:
        client.post("/api/v1/subscriptions", json={"email": email, "consent": True})
        subscriber = db.execute(
            select(Subscriber).where(Subscriber.email_hash == service.email_hash(email))
        ).scalar_one()
        _subject, html, _text = service.build_confirmation_email(db, subscriber)
        client.post("/api/v1/subscriptions/confirm", json={"token": _raw_from_last_email(html)})

        db.expire_all()
        refreshed = db.get(Subscriber, subscriber.id)
        manage_raw = service.manage_token_raw(refreshed.id, refreshed.manage_token_version)

        response = client.patch(
            "/api/v1/subscriptions/preferences",
            json={"frequency": "daily", "interests": ["ai_testing_practice"]},
            headers={"X-Subscription-Token": manage_raw},
        )
        assert response.status_code == 200
        assert response.json()["data"]["frequency"] == "daily"

        status = client.get(
            "/api/v1/subscriptions/status", headers={"X-Subscription-Token": manage_raw}
        )
        assert status.status_code == 200
        masked = status.json()["data"]["email_masked"]
        assert masked.startswith("p***@")
        assert email.lower() not in status.text
    finally:
        _purge(db, email)


def _raw_from_last_email(html: str) -> str:
    marker = "/subscribe/confirm#token="
    start = html.index(marker) + len(marker)
    return html[start:].split('"')[0]
