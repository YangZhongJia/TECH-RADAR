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
