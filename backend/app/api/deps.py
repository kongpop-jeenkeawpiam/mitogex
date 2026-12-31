from __future__ import annotations

from fastapi import Depends, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import decode_token, rate_limiter
from app.db.session import get_db
from app.models.project import Project
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)


def _load_user_from_token(token: str, db: Session, settings: Settings) -> User:
    payload = decode_token(token, expected_type="access", settings=settings)
    user = db.get(User, payload["sub"])
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated.",
        )
    return user


def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User | None:
    if credentials is None or not credentials.credentials:
        return None
    return _load_user_from_token(credentials.credentials, db, settings)


def get_optional_stream_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    token: str | None = Query(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User | None:
    """Authenticate via Authorization header or query token (for SSE/iframe/download links)."""
    raw_token = credentials.credentials if credentials and credentials.credentials else token
    if not raw_token:
        return None
    return _load_user_from_token(raw_token, db, settings)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _load_user_from_token(credentials.credentials, db, settings)


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator privileges required.",
        )
    return user


def _authorize_project_read(project: Project | None, user: User | None) -> Project:
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )
    if project.is_demo:
        return project
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to access this project.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if project.owner_id != user.id and user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this project.",
        )
    return project


def get_project_for_read(
    project_id: str,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> Project:
    project = db.get(Project, project_id)
    return _authorize_project_read(project, user)


def get_project_for_stream_read(
    project_id: str,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_stream_user),
) -> Project:
    project = db.get(Project, project_id)
    return _authorize_project_read(project, user)


def get_project_for_write(
    project_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )
    if project.owner_id != user.id and user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to modify this project.",
        )
    return project


def enforce_auth_rate_limit(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    client_host = request.client.host if request.client else "unknown"
    key = f"auth:{client_host}:{request.url.path}"
    allowed, retry_after = rate_limiter.check(
        key=key,
        limit=settings.rate_limit_auth_requests,
        window_seconds=settings.rate_limit_auth_window_seconds,
        redis_url=settings.redis_url,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication attempts. Please try again shortly.",
            headers={"Retry-After": str(retry_after)},
        )
