"""Run-history persistence + per-user isolation."""

import uuid

from fastapi.testclient import TestClient

from app.db import init_db
from app.main import _persist_run, app
from app.schemas import RunResult

init_db()
client = TestClient(app)


def _register() -> tuple[str, str]:
    email = f"user_{uuid.uuid4().hex[:8]}@example.com"
    token = client.post(
        "/auth/register", json={"email": email, "password": "secret123"}
    ).json()["access_token"]
    return email, token


def _me(token: str) -> int:
    # decode via a protected call is overkill; grab id from the DB layer instead.
    from app.auth import _decode
    # token is "Bearer"-less here
    return _decode(token)


def test_saved_run_appears_in_history():
    _, token = _register()
    user_id = _me(token)

    result = RunResult(
        run_id=uuid.uuid4().hex[:8], feature="palindrome", success=True,
        iterations=2, input_tokens=100, output_tokens=40, cost_usd=0.0,
    )
    _persist_run(user_id, result)

    rows = client.get("/runs", headers={"Authorization": f"Bearer {token}"}).json()
    assert any(r["run_id"] == result.run_id for r in rows)
    row = next(r for r in rows if r["run_id"] == result.run_id)
    assert row["input_tokens"] == 100
    assert row["success"] is True


def test_users_cannot_see_each_others_runs():
    _, token_a = _register()
    _, token_b = _register()
    id_a = _me(token_a)

    result = RunResult(run_id=uuid.uuid4().hex[:8], feature="secret",
                       success=True, iterations=1)
    _persist_run(id_a, result)

    rows_b = client.get("/runs", headers={"Authorization": f"Bearer {token_b}"}).json()
    assert all(r["run_id"] != result.run_id for r in rows_b)

    # And the detail endpoint 404s for the other user.
    r = client.get(f"/runs/{result.run_id}",
                   headers={"Authorization": f"Bearer {token_b}"})
    assert r.status_code == 404
