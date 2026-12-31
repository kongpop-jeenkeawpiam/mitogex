from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.security import hash_password, rate_limiter, verify_password
from tests.conftest import register_user


def test_health_and_security_headers(client: TestClient) -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["pipeline_mode"] == "mock"
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["x-frame-options"] == "DENY"
    assert "referrer-policy" in res.headers


def test_password_hashing_salted_and_verified() -> None:
    h1 = hash_password("MyMitoPass2026!")
    h2 = hash_password("MyMitoPass2026!")
    assert h1 != h2
    assert h1.startswith("scrypt$")
    assert verify_password("MyMitoPass2026!", h1)
    assert verify_password("MyMitoPass2026!", h2)
    assert not verify_password("WrongPassword!", h1)


def test_register_login_refresh_me_logout_flow(client: TestClient) -> None:
    reg_body, headers = register_user(client, email="alice@uni.edu")
    assert reg_body["user"]["email"] == "alice@uni.edu"
    assert reg_body["user"]["role"] == "user"
    assert "mitogex_refresh_token" in client.cookies

    # Duplicate email returns 409
    dup = client.post(
        "/api/auth/register",
        json={"email": "alice@uni.edu", "password": "AnotherPassword1!", "full_name": "Alice"},
    )
    assert dup.status_code == 409

    # /me returns user and quota
    me_res = client.get("/api/auth/me", headers=headers)
    assert me_res.status_code == 200
    me_body = me_res.json()
    assert me_body["user"]["email"] == "alice@uni.edu"
    assert me_body["quota"]["used_bytes"] == 0
    assert me_body["quota"]["quota_bytes"] > 0
    assert me_body["quota"]["retention_days"] == 30

    # Refresh issues a fresh access token using HttpOnly cookie
    ref_res = client.post("/api/auth/refresh")
    assert ref_res.status_code == 200
    ref_body = ref_res.json()
    assert ref_body["access_token"]
    assert ref_body["user"]["email"] == "alice@uni.edu"

    # Logout clears cookie; subsequent refresh fails with 401
    out_res = client.post("/api/auth/logout")
    assert out_res.status_code == 200
    assert out_res.json() == {"ok": True}
    ref_after = client.post("/api/auth/refresh")
    assert ref_after.status_code == 401

    # Login succeeds with right password and fails with wrong password
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "alice@uni.edu", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    good_login = client.post(
        "/api/auth/login",
        json={"email": "alice@uni.edu", "password": "SecurePass123!"},
    )
    assert good_login.status_code == 200
    assert good_login.json()["access_token"]


def test_me_requires_authentication(client: TestClient) -> None:
    res = client.get("/api/auth/me")
    assert res.status_code == 401


def test_auth_rate_limiting(client: TestClient, test_settings: Settings) -> None:
    rate_limiter.reset()
    test_settings.rate_limit_auth_requests = 3
    for _ in range(3):
        r = client.post(
            "/api/auth/login",
            json={"email": "nobody@uni.edu", "password": "BadPassword123!"},
        )
        assert r.status_code == 401

    blocked = client.post(
        "/api/auth/login",
        json={"email": "nobody@uni.edu", "password": "BadPassword123!"},
    )
    assert blocked.status_code == 429
    assert "retry-after" in blocked.headers
