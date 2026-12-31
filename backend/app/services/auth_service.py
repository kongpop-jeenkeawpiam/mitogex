from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.job import PipelineRun
from app.models.project import Project
from app.models.upload import ProjectFile
from app.models.user import User
from app.schemas.auth import LoginRequest, QuotaInfo, RegisterRequest


def register_user(
    db: Session,
    payload: RegisterRequest,
    settings: Settings,
) -> tuple[User, str, str]:
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name or payload.email.split("@", 1)[0],
        role="user",
        is_active=True,
        quota_bytes=settings.mitogex_default_quota_bytes,
        used_bytes=0,
        max_concurrent_jobs=settings.mitogex_max_concurrent_jobs,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    access_token = create_access_token(user.id, user.role, settings)
    refresh_token = create_refresh_token(user.id, settings)
    return user, access_token, refresh_token


def authenticate_user(
    db: Session,
    payload: LoginRequest,
    settings: Settings,
) -> tuple[User, str, str]:
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated by an administrator.",
        )

    access_token = create_access_token(user.id, user.role, settings)
    refresh_token = create_refresh_token(user.id, settings)
    return user, access_token, refresh_token


def refresh_user_session(
    db: Session,
    refresh_token: str | None,
    settings: Settings,
) -> tuple[User, str, str]:
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing refresh token.",
        )
    payload = decode_token(refresh_token, expected_type="refresh", settings=settings)
    user = db.get(User, payload["sub"])
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User session is no longer valid.",
        )

    access_token = create_access_token(user.id, user.role, settings)
    new_refresh_token = create_refresh_token(user.id, settings)
    return user, access_token, new_refresh_token


def count_active_jobs_for_user(db: Session, user_id: str) -> int:
    stmt = (
        select(func.count(PipelineRun.id))
        .join(Project, PipelineRun.project_id == Project.id)
        .where(
            Project.owner_id == user_id,
            PipelineRun.status.in_(("queued", "running")),
        )
    )
    return int(db.scalar(stmt) or 0)


def get_user_quota_info(db: Session, user: User, settings: Settings) -> QuotaInfo:
    active_jobs = count_active_jobs_for_user(db, user.id)
    return QuotaInfo(
        used_bytes=user.used_bytes,
        quota_bytes=user.quota_bytes,
        active_jobs=active_jobs,
        max_concurrent_jobs=user.max_concurrent_jobs,
        retention_days=settings.mitogex_retention_days,
    )


def recalculate_user_used_bytes(db: Session, user_id: str) -> int:
    """Recompute and persist a user's total storage usage from their project files."""
    user = db.get(User, user_id)
    if user is None:
        return 0
    total_files_bytes = int(
        db.scalar(
            select(func.coalesce(func.sum(ProjectFile.size_bytes), 0))
            .join(Project, ProjectFile.project_id == Project.id)
            .where(Project.owner_id == user_id, Project.is_demo.is_(False))
        )
        or 0
    )
    user.used_bytes = total_files_bytes
    db.add(user)
    return total_files_bytes
