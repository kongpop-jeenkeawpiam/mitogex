from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    app_name: str = "MitoGEx Public Web Platform"
    environment: str = Field(default="development", alias="ENVIRONMENT")
    debug: bool = Field(default=False, alias="DEBUG")

    # Database & Cache / Queue
    database_url: str = Field(
        default="sqlite:///./data/mitogex.db",
        alias="DATABASE_URL",
    )
    redis_url: str = Field(default="", alias="REDIS_URL")
    celery_task_always_eager: bool = Field(
        default=True,
        alias="CELERY_TASK_ALWAYS_EAGER",
    )

    # Auth & JWT
    jwt_secret_key: str = Field(
        default="mitogex-dev-secret-key-change-in-production-64chars-minimum!!",
        alias="JWT_SECRET_KEY",
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(
        default=60,
        alias="ACCESS_TOKEN_EXPIRE_MINUTES",
    )
    refresh_token_expire_days: int = Field(
        default=14,
        alias="REFRESH_TOKEN_EXPIRE_DAYS",
    )
    cookie_secure: bool = Field(default=False, alias="COOKIE_SECURE")
    cookie_samesite: str = Field(default="lax", alias="COOKIE_SAMESITE")

    # Pipeline & Storage
    mitogex_pipeline_mode: str = Field(
        default="mock",
        alias="MITOGEX_PIPELINE_MODE",
    )
    mitogex_data_dir: str = Field(
        default="./data",
        alias="MITOGEX_DATA_DIR",
    )
    mitogex_root_dir: str = Field(
        default="",
        alias="MITOGEX_ROOT_DIR",
    )
    mitogex_default_quota_bytes: int = Field(
        default=20 * 1024 * 1024 * 1024,  # 20 GB
        alias="MITOGEX_DEFAULT_QUOTA_BYTES",
    )
    mitogex_retention_days: int = Field(
        default=30,
        alias="MITOGEX_RETENTION_DAYS",
    )
    mitogex_max_concurrent_jobs: int = Field(
        default=2,
        alias="MITOGEX_MAX_CONCURRENT_JOBS",
    )
    max_upload_chunk_bytes: int = Field(
        default=16 * 1024 * 1024,  # 16 MB
        alias="MAX_UPLOAD_CHUNK_BYTES",
    )

    # Bootstrap admin & Demo
    mitogex_admin_email: str = Field(
        default="admin@mitogex.local",
        alias="MITOGEX_ADMIN_EMAIL",
    )
    mitogex_admin_password: str = Field(
        default="AdminMitoGEx2026!",
        alias="MITOGEX_ADMIN_PASSWORD",
    )
    mitogex_admin_name: str = Field(
        default="Platform Administrator",
        alias="MITOGEX_ADMIN_NAME",
    )

    # CORS & External URLs
    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://localhost:8080",
        alias="CORS_ORIGINS",
    )
    public_base_url: str = Field(default="", alias="PUBLIC_BASE_URL")
    serve_frontend: bool = Field(default=True, alias="MITOGEX_SERVE_FRONTEND")

    # Rate Limiting & PubMed Proxy
    rate_limit_auth_requests: int = Field(
        default=30,
        alias="RATE_LIMIT_AUTH_REQUESTS",
    )
    rate_limit_auth_window_seconds: int = Field(
        default=60,
        alias="RATE_LIMIT_AUTH_WINDOW_SECONDS",
    )
    pubmed_timeout_seconds: float = Field(
        default=4.0,
        alias="PUBMED_TIMEOUT_SECONDS",
    )

    # Slurm Workstation & NVIDIA Clara Parabricks Hybrid GPU Settings
    mitogex_execution_backend: str = Field(
        default="local",
        alias="MITOGEX_EXECUTION_BACKEND",
    )
    slurm_ssh_host: str = Field(default="", alias="SLURM_SSH_HOST")
    slurm_ssh_port: int = Field(default=22, alias="SLURM_SSH_PORT")
    slurm_ssh_user: str = Field(default="", alias="SLURM_SSH_USER")
    slurm_ssh_key_path: str = Field(default="", alias="SLURM_SSH_KEY_PATH")
    slurm_partition: str = Field(default="cpu", alias="SLURM_PARTITION")
    slurm_gpu_partition: str = Field(default="gpu", alias="SLURM_GPU_PARTITION")
    slurm_account: str = Field(default="", alias="SLURM_ACCOUNT")
    slurm_storage_mode: str = Field(default="shared", alias="SLURM_STORAGE_MODE")
    slurm_remote_workdir: str = Field(
        default="/data/mitogex",
        alias="SLURM_REMOTE_WORKDIR",
    )
    slurm_remote_mitogex_root: str = Field(
        default="/opt/mitogex",
        alias="SLURM_REMOTE_MITOGEX_ROOT",
    )
    slurm_time_limit: str = Field(default="12:00:00", alias="SLURM_TIME_LIMIT")
    slurm_max_cpus: int = Field(default=64, alias="SLURM_MAX_CPUS")
    slurm_max_memory_gb: int = Field(default=256, alias="SLURM_MAX_MEMORY_GB")
    slurm_max_gpus: int = Field(default=4, alias="SLURM_MAX_GPUS")

    parabricks_enabled: bool = Field(default=False, alias="PARABRICKS_ENABLED")
    parabricks_runtime: str = Field(default="apptainer", alias="PARABRICKS_RUNTIME")
    parabricks_image: str = Field(
        default="nvcr.io/nvidia/clara/clara-parabricks:4.3.1-1",
        alias="PARABRICKS_IMAGE",
    )
    parabricks_num_gpus: int = Field(default=1, alias="PARABRICKS_NUM_GPUS")

    @property
    def cors_origins_list(self) -> list[str]:
        raw = self.cors_origins.strip()
        if not raw:
            return []
        if raw.startswith("["):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return [str(item).strip() for item in parsed if str(item).strip()]
            except json.JSONDecodeError:
                pass
        return [origin.strip() for origin in raw.split(",") if origin.strip()]

    @property
    def data_path(self) -> Path:
        path = Path(self.mitogex_data_dir).expanduser().resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def mitogex_root_path(self) -> Path:
        if self.mitogex_root_dir:
            return Path(self.mitogex_root_dir).expanduser().resolve()
        # backend/app/core/config.py -> repo root is 4 levels up
        return Path(__file__).resolve().parents[3]


@lru_cache
def get_settings() -> Settings:
    return Settings()
