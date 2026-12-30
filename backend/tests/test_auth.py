"""Auth + protected-route tests via the FastAPI TestClient."""

import uuid

from fastapi.testclient import TestClient

from app.db import init_db
from app.main import app

init_db()
client = TestClient(app)


def _email() -> str:
    return f"user_{uuid.uuid4().hex[:8]}@example.com"


def test_register_and_login():
    email = _email()
    r = client.post("/auth/register", json={"email": email, "password": "secret123"})
    assert r.status_code == 200
    assert r.json()["access_token"]

    r = client.post("/auth/login", json={"email": email, "password": "secret123"})
    assert r.status_code == 200
    assert r.json()["email"] == email


def test_duplicate_register_rejected():
    email = _email()
    client.post("/auth/register", json={"email": email, "password": "secret123"})
    r = client.post("/auth/register", json={"email": email, "password": "secret123"})
    assert r.status_code == 400


def test_wrong_password_rejected():
    email = _email()
    client.post("/auth/register", json={"email": email, "password": "secret123"})
    r = client.post("/auth/login", json={"email": email, "password": "WRONG"})
    assert r.status_code == 401


def test_history_requires_auth():
    assert client.get("/runs").status_code == 401
    assert client.get("/runs", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_history_empty_for_new_user():
    email = _email()
    token = client.post(
        "/auth/register", json={"email": email, "password": "secret123"}
    ).json()["access_token"]
    r = client.get("/runs", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.json() == []
