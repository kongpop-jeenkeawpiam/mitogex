from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import FileResponse

from app.api.deps import get_project_for_read, get_project_for_stream_read
from app.core.config import Settings, get_settings
from app.models.project import Project
from app.services import export_service, results_service

router = APIRouter(prefix="/projects/{project_id}/results", tags=["results"])

IFRAME_CSP = (
    "default-src 'self' 'unsafe-inline' 'unsafe-eval' data: blob:; "
    "img-src 'self' data: blob:; "
    "style-src 'self' 'unsafe-inline' data:; "
    "font-src 'self' data:; "
    "frame-ancestors 'self'"
)


def build_report_file_response(project: Project, relative_path: str, settings: Settings) -> FileResponse:
    resolved_path, media_type = results_service.resolve_report_file(
        project, relative_path, settings
    )
    return FileResponse(
        path=resolved_path,
        media_type=media_type,
        headers={
            "Content-Security-Policy": IFRAME_CSP,
            "X-Frame-Options": "SAMEORIGIN",
            "X-Content-Type-Options": "nosniff",
        },
    )


def build_csv_response(project: Project, sample: str | None, settings: Settings) -> Response:
    content, filename = export_service.export_variants_csv(project, sample, settings)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def build_xlsx_response(project: Project, sample: str | None, settings: Settings) -> Response:
    content, filename = export_service.export_variants_xlsx(project, sample, settings)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def build_zip_response(project: Project, settings: Settings) -> Response:
    content, filename = export_service.export_project_bundle_zip(project, settings)
    return Response(
        content=content,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/summary")
def get_summary(
    project: Project = Depends(get_project_for_read),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    return results_service.get_project_results_summary(project, settings)


@router.get("/samples/{sample}/variants")
def get_variants(
    sample: str,
    search: str | None = Query(default=None),
    gene: str | None = Query(default=None),
    filter_pass: bool | None = Query(default=None),
    disease_only: bool | None = Query(default=None),
    min_heteroplasmy: float | None = Query(default=None, ge=0.0, le=1.0),
    max_heteroplasmy: float | None = Query(default=None, ge=0.0, le=1.0),
    sort_by: str = Query(default="position"),
    sort_dir: str = Query(default="asc"),
    project: Project = Depends(get_project_for_read),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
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


@router.get("/haplogroups")
def get_haplogroups(
    project: Project = Depends(get_project_for_read),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    return results_service.get_project_haplogroups(project, settings)


@router.get("/tree")
def get_tree(
    project: Project = Depends(get_project_for_read),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    return results_service.get_project_tree(project, settings)


@router.get("/reports")
def get_reports(
    sample: str | None = Query(default=None),
    project: Project = Depends(get_project_for_read),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    prefix = f"/api/projects/{project.id}/results/reports/file"
    return results_service.get_project_reports(
        project, prefix, settings, sample_name=sample
    )


@router.get("/reports/file/{relative_path:path}")
def get_report_file(
    relative_path: str,
    project: Project = Depends(get_project_for_stream_read),
    settings: Settings = Depends(get_settings),
) -> FileResponse:
    return build_report_file_response(project, relative_path, settings)


@router.get("/export/variants.csv")
def export_csv(
    sample: str | None = Query(default=None),
    project: Project = Depends(get_project_for_stream_read),
    settings: Settings = Depends(get_settings),
) -> Response:
    return build_csv_response(project, sample, settings)


@router.get("/export/variants.xlsx")
def export_xlsx(
    sample: str | None = Query(default=None),
    project: Project = Depends(get_project_for_stream_read),
    settings: Settings = Depends(get_settings),
) -> Response:
    return build_xlsx_response(project, sample, settings)


@router.get("/export/bundle.zip")
def export_bundle(
    project: Project = Depends(get_project_for_stream_read),
    settings: Settings = Depends(get_settings),
) -> Response:
    return build_zip_response(project, settings)
