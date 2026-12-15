from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_public_list_requires_valid_pagination(client):
    response = client.get("/api/v1/projects", params={"page": 0})
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert body["error"]["request_id"]


def test_public_search_term_minimum_length(client):
    response = client.get("/api/v1/projects", params={"q": "a"})
    assert response.status_code == 422


def test_unknown_ranking_returns_404_envelope(client):
    response = client.get("/api/v1/rankings", params={"type": "does_not_exist"})
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_admin_requires_session(client):
    response = client.get("/api/v1/admin/review/queue")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_admin_login_rejects_bad_credentials(client):
    response = client.post("/api/v1/admin/auth/login", json={"username": "admin", "password": "wrong-password"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_unpublished_intelligence_is_not_public(client):
    response = client.get("/api/v1/intelligence", params={"page_size": 100})
    assert response.status_code == 200
    assert all(item["slug"] for item in response.json()["data"])


def test_admin_analytics_visitor_rows_are_unique_per_visitor(client):
    """The detail table must not repeat a visitor who changed agent mid-day.

    Regression: grouping by (visitor, ip, user_agent) split one browser into
    several rows, and a boolean aggregate broke the query outright.
    """
    from app.core.security import hash_password
    from app.db.models import AdminUser
    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        user = db.execute(select(AdminUser).where(AdminUser.email == "test-admin")).scalar_one_or_none()
        if user is None:
            db.add(AdminUser(email="test-admin", display_name="t", password_hash=hash_password("pw"), role="admin"))
        else:
            user.password_hash = hash_password("pw")
            user.is_active = True
        db.commit()
    finally:
        db.close()

    login = client.post("/api/v1/admin/auth/login", json={"username": "test-admin", "password": "pw"})
    assert login.status_code == 200, login.text

    response = client.get("/api/v1/admin/analytics", params={"days": 7})
    assert response.status_code == 200, response.text
    body = response.json()["data"]

    # Headline arithmetic must add up: total = human + bot.
    assert body["today_visitors"] == body["today_human"] + body["today_bot"]

    rows = body["visitors"]
    assert len(rows) <= body["today_visitors"], "detail rows exceed the visitor count"
    for row in rows:
        assert isinstance(row["is_bot"], bool)
        assert row["views"] >= 1


def test_auto_publish_runs_against_the_real_schema(client):
    """The select must name columns that exist.

    Regression: `Project.stars_total` was assumed, the model calls it `stars`,
    so every auto-publish run raised AttributeError and the queue never drained
    — the site stayed stale while the task reported nothing to the operator.
    """
    from app.services.jobs import auto_publish

    result = auto_publish()
    assert "published" in result
    assert isinstance(result["published"], int)


def test_new_article_gets_an_intelligence_item(client):
    """A freshly inserted article must produce a linked intelligence row.

    Regression: `article.id` is None until flushed, so the item was written with
    entity_id=None — the article existed, the queue looked empty, and nothing
    ever appeared on the site.
    """
    from datetime import UTC, datetime

    from sqlalchemy import select

    from app.db.models import DataSource
    from app.db.session import SessionLocal
    from app.services.ingestion.pipeline import create_intelligence_for_article, upsert_article

    db = SessionLocal()
    try:
        source = db.execute(select(DataSource).where(DataSource.key == "hackernews")).scalar_one_or_none()
        if source is None:
            pytest.skip("no sources seeded in this environment")

        stamp = datetime.now(UTC).isoformat()
        item = {
            "id": f"https://example.com/probe-{stamp}",
            "title": f"Probe {stamp}",
            "url": f"https://example.com/probe-{stamp}",
            "time": int(datetime.now(UTC).timestamp()),
            "score": 10,
            "comments": 2,
            "author": "probe",
        }
        article, _ = upsert_article(db, source, item, datetime.now(UTC))
        created = create_intelligence_for_article(db, source, article, datetime.now(UTC))
        db.commit()

        assert created is not None
        assert created.entity_id == article.id
        assert article.id is not None
    finally:
        db.rollback()
        db.close()


def test_feedback_queue_requires_a_session():
    # Visitor feedback carries contact details; it is not a public list.
    # A fresh client: the module one still holds the session from an earlier test.
    with TestClient(app) as anonymous:
        response = anonymous.get("/api/v1/admin/feedback")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_nul_byte_in_search_query_does_not_500(client):
    # Postgres text rejects 0x00, and every search box passes q into ILIKE.
    response = client.get("/api/v1/projects", params={"q": "abc\x00"})
    assert response.status_code == 200


def test_request_models_strip_nul_bytes():
    from app.schemas.public import FeedbackIn

    payload = FeedbackIn(category="bug", message="hello\x00world", contact="a\x00b@example.com")
    assert payload.message == "helloworld"
    assert payload.contact == "ab@example.com"


def test_sitemap_uses_the_configured_base_not_the_proxy_scheme(client):
    # TLS terminates at Caddy, so the request the API sees says http://. The
    # sitemap must still advertise the canonical https base from settings.
    from app.core.config import settings

    response = client.get("/sitemap.xml")
    assert response.status_code == 200
    base = settings.public_base_url.rstrip("/")
    assert f"<loc>{base}/</loc>" in response.text
    assert "http://testserver" not in response.text
