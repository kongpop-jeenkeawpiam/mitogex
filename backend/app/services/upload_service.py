from __future__ import annotations

import hashlib
import os
from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.storage import (
    analyze_project_files,
    get_project_storage_dirs,
    infer_sample_and_pair,
    validate_upload_filename,
)
from app.models.project import Project
from app.models.upload import ProjectFile, UploadSession
from app.models.user import User
from app.schemas.upload import (
    PairingSummary,
    ProjectFileOut,
    ProjectFilesResponse,
    UploadChunkResponse,
    UploadCompleteResponse,
    UploadInitRequest,
    UploadInitResponse,
)
from app.services.auth_service import recalculate_user_used_bytes


def _recalculate_project_storage(db: Session, project: Project) -> int:
    total = int(
        db.scalar(
            select(func.coalesce(func.sum(ProjectFile.size_bytes), 0)).where(
                ProjectFile.project_id == project.id
            )
        )
        or 0
    )
    project.storage_bytes = total
    db.add(project)
    return total


def _pending_upload_reserved_bytes(db: Session, user_id: str) -> int:
    return int(
        db.scalar(
            select(func.coalesce(func.sum(UploadSession.total_size), 0)).where(
                UploadSession.user_id == user_id,
                UploadSession.status == "in_progress",
            )
        )
        or 0
    )


def init_upload_session(
    db: Session,
    project: Project,
    user: User,
    payload: UploadInitRequest,
    settings: Settings,
) -> UploadInitResponse:
    if project.is_demo:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Files cannot be uploaded to the read-only Demo Cohort.",
        )

    safe_filename, _file_type = validate_upload_filename(payload.filename)

    # Check if replacing an existing file of the same name to calculate accurate quota delta
    existing_file = db.scalar(
        select(ProjectFile).where(
            ProjectFile.project_id == project.id,
            ProjectFile.filename == safe_filename,
        )
    )
    existing_size = existing_file.size_bytes if existing_file else 0
    reserved_bytes = _pending_upload_reserved_bytes(db, user.id)
    projected_usage = user.used_bytes - existing_size + reserved_bytes + payload.total_size
    if projected_usage > user.quota_bytes:
        raise HTTPException(
            status_code=getattr(status, "HTTP_413_CONTENT_TOO_LARGE", 413),
            detail=(
                f"Upload exceeds your storage quota ({user.quota_bytes} bytes). "
                "Delete old projects or request a quota increase from an administrator."
            ),
        )

    dirs = get_project_storage_dirs(settings, project.id)
    session_obj = UploadSession(
        project_id=project.id,
        user_id=user.id,
        filename=safe_filename,
        total_size=payload.total_size,
        chunk_size=min(payload.chunk_size, settings.max_upload_chunk_bytes),
        uploaded_bytes=0,
        expected_sha256=payload.sha256,
        temp_path="",
        status="in_progress",
    )
    db.add(session_obj)
    db.flush()

    temp_file = dirs["chunks_dir"] / f"{session_obj.id}.part"
    temp_file.touch(exist_ok=True)
    session_obj.temp_path = str(temp_file)

    if project.status == "created":
        project.status = "uploading"
        db.add(project)

    db.commit()
    db.refresh(session_obj)

    return UploadInitResponse(
        upload_id=session_obj.id,
        chunk_size=session_obj.chunk_size,
        uploaded_bytes=session_obj.uploaded_bytes,
        total_size=session_obj.total_size,
        status=session_obj.status,
    )


def write_upload_chunk(
    db: Session,
    project: Project,
    upload_id: str,
    offset: int,
    chunk_data: bytes,
    settings: Settings,
) -> UploadChunkResponse:
    session_obj = db.scalar(
        select(UploadSession).where(
            UploadSession.id == upload_id,
            UploadSession.project_id == project.id,
        )
    )
    if session_obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Upload session not found.",
        )
    if session_obj.status != "in_progress":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Upload session is already {session_obj.status}.",
        )
    if offset < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Chunk offset must be non-negative.",
        )
    if len(chunk_data) > settings.max_upload_chunk_bytes:
        raise HTTPException(
            status_code=getattr(status, "HTTP_413_CONTENT_TOO_LARGE", 413),
            detail=f"Chunk size exceeds maximum allowed ({settings.max_upload_chunk_bytes} bytes).",
        )
    if offset + len(chunk_data) > session_obj.total_size:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Chunk writes past declared total_size.",
        )

    temp_path = Path(session_obj.temp_path)
    temp_path.parent.mkdir(parents=True, exist_ok=True)
    if not temp_path.exists():
        temp_path.touch()

    with temp_path.open("r+b") as handle:
        handle.seek(offset)
        handle.write(chunk_data)
        handle.flush()

    session_obj.uploaded_bytes = max(session_obj.uploaded_bytes, offset + len(chunk_data))
    db.add(session_obj)
    db.commit()
    db.refresh(session_obj)

    progress = (
        round((session_obj.uploaded_bytes / session_obj.total_size) * 100.0, 2)
        if session_obj.total_size > 0
        else 100.0
    )
    return UploadChunkResponse(
        upload_id=session_obj.id,
        uploaded_bytes=session_obj.uploaded_bytes,
        total_size=session_obj.total_size,
        progress=min(progress, 100.0),
    )


def _compute_file_sha256(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def complete_upload_session(
    db: Session,
    project: Project,
    user: User,
    upload_id: str,
    settings: Settings,
) -> UploadCompleteResponse:
    session_obj = db.scalar(
        select(UploadSession).where(
            UploadSession.id == upload_id,
            UploadSession.project_id == project.id,
        )
    )
    if session_obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Upload session not found.",
        )
    if session_obj.status != "in_progress":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Upload session is already {session_obj.status}.",
        )

    temp_path = Path(session_obj.temp_path)
    if not temp_path.exists():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file buffer is missing on disk.",
        )

    actual_size = temp_path.stat().st_size
    if actual_size != session_obj.total_size:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Incomplete upload: expected {session_obj.total_size} bytes, "
                f"received {actual_size} bytes."
            ),
        )

    computed_sha256 = _compute_file_sha256(temp_path)
    if session_obj.expected_sha256 and computed_sha256 != session_obj.expected_sha256:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="SHA-256 checksum mismatch for uploaded file.",
        )

    dirs = get_project_storage_dirs(settings, project.id)
    final_path = dirs["uploads_dir"] / session_obj.filename
    os.replace(temp_path, final_path)

    sample_name, read_pair, file_type = infer_sample_and_pair(session_obj.filename)

    existing_file = db.scalar(
        select(ProjectFile).where(
            ProjectFile.project_id == project.id,
            ProjectFile.filename == session_obj.filename,
        )
    )
    if existing_file is not None:
        existing_file.file_type = file_type
        existing_file.sample_name = sample_name
        existing_file.read_pair = read_pair
        existing_file.size_bytes = actual_size
        existing_file.sha256 = computed_sha256
        existing_file.storage_path = str(final_path)
        file_record = existing_file
    else:
        file_record = ProjectFile(
            project_id=project.id,
            filename=session_obj.filename,
            file_type=file_type,
            sample_name=sample_name,
            read_pair=read_pair,
            size_bytes=actual_size,
            sha256=computed_sha256,
            storage_path=str(final_path),
        )
        db.add(file_record)

    session_obj.uploaded_bytes = actual_size
    session_obj.status = "completed"
    db.add(session_obj)
    db.flush()

    all_files = list(
        db.scalars(
            select(ProjectFile)
            .where(ProjectFile.project_id == project.id)
            .order_by(ProjectFile.filename)
        )
    )
    pairing = analyze_project_files(all_files)

    if pairing["detected_input_type"] in ("fastq", "bam"):
        project.input_type = pairing["detected_input_type"]
    if project.status in ("created", "uploading"):
        project.status = "ready"

    _recalculate_project_storage(db, project)
    if project.owner_id:
        recalculate_user_used_bytes(db, project.owner_id)
    elif user.id:
        recalculate_user_used_bytes(db, user.id)

    db.commit()
    db.refresh(file_record)

    return UploadCompleteResponse(
        file=ProjectFileOut.model_validate(file_record),
        pairing=PairingSummary(**pairing),
    )


def cancel_upload_session(db: Session, project: Project, upload_id: str) -> dict[str, bool]:
    session_obj = db.scalar(
        select(UploadSession).where(
            UploadSession.id == upload_id,
            UploadSession.project_id == project.id,
        )
    )
    if session_obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Upload session not found.",
        )

    temp_path = Path(session_obj.temp_path)
    if temp_path.exists():
        try:
            temp_path.unlink()
        except OSError:
            pass

    session_obj.status = "cancelled"
    db.add(session_obj)
    db.commit()
    return {"ok": True}


def list_project_files(db: Session, project: Project) -> ProjectFilesResponse:
    files = list(
        db.scalars(
            select(ProjectFile)
            .where(ProjectFile.project_id == project.id)
            .order_by(ProjectFile.filename)
        )
    )
    pairing = analyze_project_files(files)
    return ProjectFilesResponse(
        files=[ProjectFileOut.model_validate(f) for f in files],
        detected_input_type=pairing["detected_input_type"],
        samples=pairing["samples"],
        warnings=pairing["warnings"],
    )


def delete_project_file(
    db: Session,
    project: Project,
    file_id: str,
) -> ProjectFilesResponse:
    if project.is_demo:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Files in the read-only Demo Cohort cannot be deleted.",
        )
    file_record = db.scalar(
        select(ProjectFile).where(
            ProjectFile.id == file_id,
            ProjectFile.project_id == project.id,
        )
    )
    if file_record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project file not found.",
        )

    disk_path = Path(file_record.storage_path)
    if disk_path.exists():
        try:
            disk_path.unlink()
        except OSError:
            pass

    db.delete(file_record)
    db.flush()

    _recalculate_project_storage(db, project)
    if project.owner_id:
        recalculate_user_used_bytes(db, project.owner_id)

    db.commit()
    return list_project_files(db, project)
