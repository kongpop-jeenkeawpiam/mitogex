from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.core.security import rate_limiter
from app.db.session import SessionLocal, configure_database
from app.main import create_app
from app.services.pubmed_service import pubmed_service


@pytest.fixture()
def test_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Settings:
    db_file = tmp_path / "test_mitogex.db"
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    db_url = f"sqlite:///{db_file.as_posix()}"

    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("MITOGEX_DATA_DIR", str(data_dir))
    monkeypatch.setenv("MITOGEX_PIPELINE_MODE", "mock")
    monkeypatch.setenv("CELERY_TASK_ALWAYS_EAGER", "true")
    monkeypatch.setenv("REDIS_URL", "")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-for-mitogex-unit-tests-only-123456")
    monkeypatch.setenv("MITOGEX_ADMIN_EMAIL", "admin@test.local")
    monkeypatch.setenv("MITOGEX_ADMIN_PASSWORD", "AdminPass123!")
    monkeypatch.setenv("RATE_LIMIT_AUTH_REQUESTS", "100")
    monkeypatch.setenv("PUBMED_TIMEOUT_SECONDS", "0.5")

    get_settings.cache_clear()
    rate_limiter.reset()
    pubmed_service.clear_cache()

    settings = Settings()
    configure_database(settings.database_url)
    return settings


@pytest.fixture()
def client(test_settings: Settings):
    app = create_app(custom_settings=test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def db_session(test_settings: Settings):
    with SessionLocal() as session:
        yield session


def register_user(
    client: TestClient,
    email: str = "researcher@lab.org",
    password: str = "SecurePass123!",
    full_name: str = "Dr. Mito Researcher",
) -> tuple[dict[str, Any], dict[str, str]]:
    res = client.post(
        "/api/auth/register",
        json={"email": email, "password": password, "full_name": full_name},
    )
    assert res.status_code == 201, res.text
    body = res.json()
    headers = {"Authorization": f"Bearer {body['access_token']}"}
    return body, headers


def login_admin(client: TestClient) -> tuple[dict[str, Any], dict[str, str]]:
    res = client.post(
        "/api/auth/login",
        json={"email": "admin@test.local", "password": "AdminPass123!"},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    headers = {"Authorization": f"Bearer {body['access_token']}"}
    return body, headers
