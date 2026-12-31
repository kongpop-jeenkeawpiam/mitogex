from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import (
    get_current_user,
    get_project_for_read,
    get_project_for_stream_read,
    get_project_for_write,
)
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models.project import Project
from app.models.user import User
from app.schemas.project import (
    PipelineRunDetail,
    ProjectCreateRequest,
    ProjectDetail,
    ProjectListResponse,
    ProjectLogsResponse,
    ProjectStepsResponse,
    RunProjectRequest,
)
from app.services import project_service

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=ProjectListResponse)
def list_projects(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ProjectListResponse:
    return project_service.list_projects_for_user(db, user, settings)


@router.get("/demo", response_model=ProjectDetail)
def get_demo_project(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ProjectDetail:
    return project_service.get_demo_project_detail(db, settings)


@router.post("", response_model=ProjectDetail, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ProjectDetail:
    return project_service.create_project(db, user, payload, settings)


@router.get("/{project_id}", response_model=ProjectDetail)
def get_project(
    project: Project = Depends(get_project_for_read),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ProjectDetail:
    return project_service.serialize_project_detail(db, project, settings)


@router.delete("/{project_id}")
def delete_project(
    project: Project = Depends(get_project_for_write),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, bool]:
    return project_service.delete_project(db, project, settings)


@router.post(
    "/{project_id}/run",
    response_model=PipelineRunDetail,
    status_code=status.HTTP_202_ACCEPTED,
)
def run_project(
    payload: RunProjectRequest,
    project: Project = Depends(get_project_for_write),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PipelineRunDetail:
    return project_service.start_pipeline_run(db, project, user, payload, settings)


@router.post("/{project_id}/cancel", response_model=PipelineRunDetail)
def cancel_project_run(
    project: Project = Depends(get_project_for_write),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PipelineRunDetail:
    return project_service.cancel_pipeline_run(db, project, settings)


@router.get("/{project_id}/steps", response_model=ProjectStepsResponse)
def get_project_steps(
    project: Project = Depends(get_project_for_read),
    db: Session = Depends(get_db),
) -> ProjectStepsResponse:
    return project_service.get_project_steps(db, project)


@router.get("/{project_id}/logs", response_model=ProjectLogsResponse)
def get_project_logs(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=500, ge=1, le=5000),
    project: Project = Depends(get_project_for_read),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ProjectLogsResponse:
    return project_service.read_project_logs(db, project, offset, limit, settings)


@router.get("/{project_id}/logs/stream")
def stream_project_logs(
    project: Project = Depends(get_project_for_stream_read),
    settings: Settings = Depends(get_settings),
) -> StreamingResponse:
    generator = project_service.stream_project_events(project.id, settings)
    return StreamingResponse(
        generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
