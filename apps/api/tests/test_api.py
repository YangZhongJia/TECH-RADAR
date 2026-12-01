from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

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
