from __future__ import annotations

from fastapi import APIRouter, Cookie, Depends, Response, status
from sqlalchemy.orm import Session

from app.api.deps import enforce_auth_rate_limit, get_current_user
from app.core.config import Settings, get_settings
from app.core.security import REFRESH_COOKIE_NAME
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    LogoutResponse,
    MeResponse,
    RegisterRequest,
    UserPublic,
)
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_refresh_cookie(response: Response, refresh_token: str, settings: Settings) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=settings.refresh_token_expire_days * 24 * 60 * 60,
        path="/api/auth",
    )


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
def register(
    payload: RegisterRequest,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    user, access_token, refresh_token = auth_service.register_user(db, payload, settings)
    _set_refresh_cookie(response, refresh_token, settings)
    return AuthResponse(
        user=UserPublic.model_validate(user),
        access_token=access_token,
    )


@router.post(
    "/login",
    response_model=AuthResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
def login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    user, access_token, refresh_token = auth_service.authenticate_user(db, payload, settings)
    _set_refresh_cookie(response, refresh_token, settings)
    return AuthResponse(
        user=UserPublic.model_validate(user),
        access_token=access_token,
    )


@router.post(
    "/refresh",
    response_model=AuthResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
def refresh(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    user, access_token, new_refresh = auth_service.refresh_user_session(
        db, refresh_token, settings
    )
    _set_refresh_cookie(response, new_refresh, settings)
    return AuthResponse(
        user=UserPublic.model_validate(user),
        access_token=access_token,
    )


@router.post("/logout", response_model=LogoutResponse)
def logout(response: Response, settings: Settings = Depends(get_settings)) -> LogoutResponse:
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path="/api/auth",
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
    )
    return LogoutResponse(ok=True)


@router.get("/me", response_model=MeResponse)
def me(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MeResponse:
    quota = auth_service.get_user_quota_info(db, user, settings)
    return MeResponse(
        user=UserPublic.model_validate(user),
        quota=quota,
    )
