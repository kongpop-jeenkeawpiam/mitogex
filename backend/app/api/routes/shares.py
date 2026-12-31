from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_project_for_write
from app.api.routes.results import (
    build_csv_response,
    build_report_file_response,
    build_xlsx_response,
    build_zip_response,
)
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models.project import Project
from app.models.user import User
from app.schemas.share import (
    PublicShareDetail,
    ShareCreateRequest,
    ShareLinkOut,
    ShareListResponse,
)
from app.services import project_service, results_service, share_service

router = APIRouter(tags=["shares"])


@router.post(
    "/projects/{project_id}/shares",
    response_model=ShareLinkOut,
    status_code=status.HTTP_201_CREATED,
)
def create_share(
    payload: ShareCreateRequest,
    project: Project = Depends(get_project_for_write),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ShareLinkOut:
    return share_service.create_share_link(db, project, user, payload, settings)


@router.get("/projects/{project_id}/shares", response_model=ShareListResponse)
def list_shares(
    project: Project = Depends(get_project_for_write),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ShareListResponse:
    return share_service.list_share_links(db, project, settings)


@router.delete("/projects/{project_id}/shares/{share_id}", response_model=ShareLinkOut)
def revoke_share(
    share_id: str,
    project: Project = Depends(get_project_for_write),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ShareLinkOut:
    return share_service.revoke_share_link(db, project, share_id, settings)


@router.get("/share/{token}", response_model=PublicShareDetail)
def get_public_share(
    token: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PublicShareDetail:
    link, project = share_service.resolve_active_share(db, token)
    return PublicShareDetail(
        token=link.token,
        project=project_service.serialize_project_detail(db, project, settings),
        expires_at=link.expires_at,
        read_only=True,
    )


@router.get("/share/{token}/results/summary")
def shared_summary(
    token: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    _, project = share_service.resolve_active_share(db, token)
    return results_service.get_project_results_summary(project, settings)


@router.get("/share/{token}/results/samples/{sample}/variants")
def shared_variants(
    token: str,
    sample: str,
    search: str | None = Query(default=None),
    gene: str | None = Query(default=None),
    filter_pass: bool | None = Query(default=None),
    disease_only: bool | None = Query(default=None),
    min_heteroplasmy: float | None = Query(default=None, ge=0.0, le=1.0),
    max_heteroplasmy: float | None = Query(default=None, ge=0.0, le=1.0),
    sort_by: str = Query(default="position"),
    sort_dir: str = Query(default="asc"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    _, project = share_service.resolve_active_share(db, token)
    return results_service.get_sample_variants(
        project=project,
        sample=sample,
        settings=settings,
        search=search,
        gene=gene,
        filter_pass=filter_pass,
        disease_only=disease_only,
        min_heteroplasmy=min_heteroplasmy,
        max_heteroplasmy=max_heteroplasmy,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )


@router.get("/share/{token}/results/haplogroups")
def shared_haplogroups(
    token: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    _, project = share_service.resolve_active_share(db, token)
    return results_service.get_project_haplogroups(project, settings)


@router.get("/share/{token}/results/tree")
def shared_tree(
    token: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    _, project = share_service.resolve_active_share(db, token)
    return results_service.get_project_tree(project, settings)


@router.get("/share/{token}/results/reports")
def shared_reports(
    token: str,
    sample: str | None = Query(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    _, project = share_service.resolve_active_share(db, token)
    prefix = f"/api/share/{token}/results/reports/file"
    return results_service.get_project_reports(
        project, prefix, settings, sample_name=sample
    )


@router.get("/share/{token}/results/reports/file/{relative_path:path}")
def shared_report_file(
    token: str,
    relative_path: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> FileResponse:
    _, project = share_service.resolve_active_share(db, token)
    return build_report_file_response(project, relative_path, settings)


@router.get("/share/{token}/results/export/variants.csv")
def shared_export_csv(
    token: str,
    sample: str | None = Query(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    _, project = share_service.resolve_active_share(db, token)
    return build_csv_response(project, sample, settings)


@router.get("/share/{token}/results/export/variants.xlsx")
def shared_export_xlsx(
    token: str,
    sample: str | None = Query(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    _, project = share_service.resolve_active_share(db, token)
    return build_xlsx_response(project, sample, settings)


@router.get("/share/{token}/results/export/bundle.zip")
def shared_export_bundle(
    token: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    _, project = share_service.resolve_active_share(db, token)
    return build_zip_response(project, settings)
