from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_project_for_read, get_project_for_write
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models.project import Project
from app.models.user import User
from app.schemas.upload import (
    ProjectFilesResponse,
    UploadChunkResponse,
    UploadCompleteResponse,
    UploadInitRequest,
    UploadInitResponse,
)
from app.services import upload_service

router = APIRouter(prefix="/projects/{project_id}", tags=["uploads"])


@router.post(
    "/uploads/init",
    response_model=UploadInitResponse,
    status_code=status.HTTP_201_CREATED,
)
def init_upload(
    payload: UploadInitRequest,
    project: Project = Depends(get_project_for_write),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UploadInitResponse:
    return upload_service.init_upload_session(db, project, user, payload, settings)


@router.put("/uploads/{upload_id}/chunk", response_model=UploadChunkResponse)
async def upload_chunk(
    upload_id: str,
    request: Request,
    offset: int = Query(ge=0),
    project: Project = Depends(get_project_for_write),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UploadChunkResponse:
    content_type = request.headers.get("content-type", "").lower()
    if "multipart/form-data" in content_type:
        form = await request.form()
        uploaded = form.get("chunk") or form.get("file")
        if uploaded is None or not hasattr(uploaded, "read"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Multipart upload must include a 'chunk' or 'file' part.",
            )
        chunk_bytes = await uploaded.read()
    else:
        chunk_bytes = await request.body()

    return upload_service.write_upload_chunk(
        db=db,
        project=project,
        upload_id=upload_id,
        offset=offset,
        chunk_data=chunk_bytes,
        settings=settings,
    )


@router.post("/uploads/{upload_id}/complete", response_model=UploadCompleteResponse)
def complete_upload(
    upload_id: str,
    project: Project = Depends(get_project_for_write),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UploadCompleteResponse:
    return upload_service.complete_upload_session(db, project, user, upload_id, settings)


@router.delete("/uploads/{upload_id}")
def cancel_upload(
    upload_id: str,
    project: Project = Depends(get_project_for_write),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    return upload_service.cancel_upload_session(db, project, upload_id)


@router.get("/files", response_model=ProjectFilesResponse)
def list_files(
    project: Project = Depends(get_project_for_read),
    db: Session = Depends(get_db),
) -> ProjectFilesResponse:
    return upload_service.list_project_files(db, project)


@router.delete("/files/{file_id}", response_model=ProjectFilesResponse)
def delete_file(
    file_id: str,
    project: Project = Depends(get_project_for_write),
    db: Session = Depends(get_db),
) -> ProjectFilesResponse:
    return upload_service.delete_project_file(db, project, file_id)
