from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models.user import User
from app.schemas.admin import (
    AdminCleanupResponse,
    AdminComputeResponse,
    AdminComputeTestResponse,
    AdminJobsResponse,
    AdminStatsResponse,
    AdminUserItem,
    AdminUsersResponse,
    AdminUserUpdateRequest,
)
from app.services import admin_service

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/stats", response_model=AdminStatsResponse)
def admin_stats(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AdminStatsResponse:
    return admin_service.get_platform_stats(db, settings)


@router.get("/users", response_model=AdminUsersResponse)
def admin_list_users(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminUsersResponse:
    return admin_service.list_admin_users(db)


@router.patch("/users/{user_id}", response_model=AdminUserItem)
def admin_update_user(
    user_id: str,
    payload: AdminUserUpdateRequest,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminUserItem:
    return admin_service.update_admin_user(db, user_id, payload, admin_user)


@router.get("/jobs", response_model=AdminJobsResponse)
def admin_list_jobs(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminJobsResponse:
    return admin_service.list_admin_jobs(db)


@router.post("/cleanup", response_model=AdminCleanupResponse)
def admin_run_cleanup(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AdminCleanupResponse:
    return admin_service.run_retention_cleanup(db, settings)


@router.get("/compute", response_model=AdminComputeResponse)
def admin_get_compute(
    _admin: User = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> AdminComputeResponse:
    return admin_service.get_admin_compute_config(settings)


@router.post("/compute/test", response_model=AdminComputeTestResponse)
def admin_test_compute(
    _admin: User = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> AdminComputeTestResponse:
    return admin_service.test_slurm_workstation(settings)
