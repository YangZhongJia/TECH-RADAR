from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.db.models import SiteLike
from app.db.session import SessionLocal
from app.main import app
from app.services.likes import COOKIE_NAME, SEED_LIKES


@pytest.fixture()
def client():
    db = SessionLocal()
    try:
        db.execute(delete(SiteLike))
        db.commit()
    finally:
        db.close()
    with TestClient(app) as c:
        yield c


def test_total_starts_at_seed(client):
    body = client.get("/api/v1/likes").json()["data"]
    assert body["total"] == SEED_LIKES
    assert body["liked"] is False


def test_one_click_adds_one(client):
    before = client.get("/api/v1/likes").json()["data"]["total"]
    body = client.post("/api/v1/likes").json()["data"]
    assert body["total"] == before + 1
    assert body["liked"] is True


def test_repeat_click_does_not_double_count(client):
    first = client.post("/api/v1/likes").json()["data"]
    second = client.post("/api/v1/likes").json()["data"]
    assert second["total"] == first["total"]
    assert second["liked"] is True


def test_like_survives_a_new_client_with_the_same_cookie(client):
    """A refresh keeps the cookie, so the vote is still there."""
    client.post("/api/v1/likes")
    token = client.cookies.get(COOKIE_NAME)
    assert token

    other = TestClient(app)
    other.cookies.set(COOKIE_NAME, token)
    body = other.get("/api/v1/likes").json()["data"]
    assert body["liked"] is True


def test_client_sent_total_is_ignored(client):
    """The endpoint takes no body; a forged count cannot move the total."""
    before = client.get("/api/v1/likes").json()["data"]["total"]
    body = client.post("/api/v1/likes", json={"total": 999999}).json()["data"]
    assert body["total"] == before + 1


def test_new_cookie_from_same_client_does_not_vote_twice(client):
    """Clearing cookies is not a way to vote again: the fingerprint still matches."""
    first = client.post("/api/v1/likes").json()["data"]
    client.cookies.clear()
    second = client.post("/api/v1/likes").json()["data"]
    assert second["total"] == first["total"]
    assert second["liked"] is True


def test_two_distinct_clients_each_count(client):
    first = client.post("/api/v1/likes").json()["data"]
    other = TestClient(app, headers={"user-agent": "a-different-browser/1.0"})
    second = other.post("/api/v1/likes").json()["data"]
    assert second["total"] == first["total"] + 1
