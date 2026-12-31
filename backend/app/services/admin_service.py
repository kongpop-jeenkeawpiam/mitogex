from __future__ import annotations

from datetime import timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.storage import remove_project_directory
from app.db.base import utcnow
from app.models.job import PipelineRun
from app.models.project import Project
from app.models.user import User
from app.schemas.admin import (
    AdminCleanupResponse,
    AdminComputeResponse,
    AdminComputeTestResponse,
    AdminJobItem,
    AdminJobsResponse,
    AdminStatsResponse,
    AdminUserItem,
    AdminUsersResponse,
    AdminUserUpdateRequest,
    ComputeBackendOption,
    ComputeCapabilitiesResponse,
    ParabricksCapabilities,
    SlurmCapabilities,
)
from app.services.auth_service import recalculate_user_used_bytes


def build_slurm_config(settings: Settings):
    from app.pipeline.parabricks import ParabricksConfig
    from app.pipeline.slurm_backend import SlurmConfig

    pb_cfg = ParabricksConfig(
        enabled=settings.parabricks_enabled,
        runtime=settings.parabricks_runtime,  # type: ignore[arg-type]
        image=settings.parabricks_image,
        num_gpus=settings.parabricks_num_gpus,
    )
    return SlurmConfig(
        ssh_host=settings.slurm_ssh_host,
        ssh_port=settings.slurm_ssh_port,
        ssh_user=settings.slurm_ssh_user,
        ssh_key_path=settings.slurm_ssh_key_path,
        partition=settings.slurm_partition,
        gpu_partition=settings.slurm_gpu_partition,
        account=settings.slurm_account,
        storage_mode=settings.slurm_storage_mode,  # type: ignore[arg-type]
        local_data_root=settings.data_path,
        remote_workdir=settings.slurm_remote_workdir,
        remote_mitogex_root=settings.slurm_remote_mitogex_root,
        time_limit=settings.slurm_time_limit,
        max_cpus=settings.slurm_max_cpus,
        max_memory_gb=settings.slurm_max_memory_gb,
        max_gpus=settings.slurm_max_gpus,
        parabricks=pb_cfg,
    )


def get_compute_capabilities(settings: Settings) -> ComputeCapabilitiesResponse:
    is_mock = settings.mitogex_pipeline_mode.strip().lower() == "mock"
    slurm_configured = bool(settings.slurm_ssh_host.strip() and settings.slurm_ssh_user.strip())
    slurm_available = slurm_configured or is_mock
    pb_available = settings.parabricks_enabled or is_mock

    default_backend = (
        "slurm"
        if settings.mitogex_execution_backend.strip().lower() == "slurm" and slurm_available
        else "local"
    )

    backends = [
        ComputeBackendOption(
            id="local",
            label="Local Worker",
            available=True,
            simulated=is_mock,
            reason=None,
        ),
        ComputeBackendOption(
            id="slurm",
            label="Slurm Workstation",
            available=slurm_available,
            simulated=is_mock and not slurm_configured,
            reason=(
                None
                if slurm_available
                else "Slurm workstation SSH host/user not configured on this server."
            ),
        ),
    ]

    if settings.parabricks_enabled:
        pb_note = (
            "Hybrid GPU+CPU: NVIDIA Parabricks pbrun fq2bam accelerates WGS/WES alignment, "
            "sorting, and BAM indexing on GPU; Broad MitochondriaPipeline.wdl runs circular chrM Mutect2."
        )
    elif is_mock:
        pb_note = (
            "Simulated in mock mode — configure PARABRICKS_ENABLED=true on a GPU host or Slurm workstation "
            "to execute real pbrun fq2bam jobs."
        )
    else:
        pb_note = "NVIDIA Clara Parabricks is not enabled on this server (set PARABRICKS_ENABLED=true)."

    return ComputeCapabilitiesResponse(
        pipeline_mode=settings.mitogex_pipeline_mode,
        default_backend=default_backend,  # type: ignore[arg-type]
        backends=backends,
        parabricks=ParabricksCapabilities(
            available=pb_available,
            simulated=is_mock and not settings.parabricks_enabled,
            runtime=settings.parabricks_runtime,
            image=settings.parabricks_image,
            default_gpus=max(1, settings.parabricks_num_gpus),
            max_gpus=max(1, settings.slurm_max_gpus),
            note=pb_note,
        ),
        slurm=SlurmCapabilities(
            configured=slurm_configured,
            simulated=is_mock and not slurm_configured,
            default_partition=settings.slurm_partition,
            gpu_partition=settings.slurm_gpu_partition,
            storage_mode=settings.slurm_storage_mode,
            max_cpus=settings.slurm_max_cpus,
            max_memory_gb=settings.slurm_max_memory_gb,
            max_gpus=settings.slurm_max_gpus,
            default_time_limit=settings.slurm_time_limit,
        ),
    )


def get_admin_compute_config(settings: Settings) -> AdminComputeResponse:
    return AdminComputeResponse(
        pipeline_mode=settings.mitogex_pipeline_mode,
        default_backend=settings.mitogex_execution_backend,
        slurm_configured=bool(settings.slurm_ssh_host.strip() and settings.slurm_ssh_user.strip()),
        slurm_ssh_host=settings.slurm_ssh_host.strip() or None,
        slurm_ssh_port=settings.slurm_ssh_port,
        slurm_ssh_user=settings.slurm_ssh_user.strip() or None,
        slurm_ssh_key_configured=bool(settings.slurm_ssh_key_path.strip()),
        slurm_partition=settings.slurm_partition,
        slurm_gpu_partition=settings.slurm_gpu_partition,
        slurm_account=settings.slurm_account.strip() or None,
        slurm_storage_mode=settings.slurm_storage_mode,
        slurm_remote_workdir=settings.slurm_remote_workdir,
        slurm_remote_mitogex_root=settings.slurm_remote_mitogex_root,
        slurm_time_limit=settings.slurm_time_limit,
        slurm_max_cpus=settings.slurm_max_cpus,
        slurm_max_memory_gb=settings.slurm_max_memory_gb,
        slurm_max_gpus=settings.slurm_max_gpus,
        parabricks_enabled=settings.parabricks_enabled,
        parabricks_runtime=settings.parabricks_runtime,
        parabricks_image=settings.parabricks_image,
        parabricks_num_gpus=settings.parabricks_num_gpus,
    )


def test_slurm_workstation(settings: Settings) -> AdminComputeTestResponse:
    from app.pipeline.slurm_backend import SlurmBackend

    result = SlurmBackend(build_slurm_config(settings)).test_connection()
    return AdminComputeTestResponse(**result)


def get_platform_stats(db: Session, settings: Settings) -> AdminStatsResponse:
    total_users = int(db.scalar(select(func.count(User.id))) or 0)
    active_jobs = int(
        db.scalar(select(func.count(PipelineRun.id)).where(PipelineRun.status == "running")) or 0
    )
    queued_jobs = int(
        db.scalar(select(func.count(PipelineRun.id)).where(PipelineRun.status == "queued")) or 0
    )
    total_projects = int(db.scalar(select(func.count(Project.id))) or 0)
    total_storage_bytes = int(
        db.scalar(select(func.coalesce(func.sum(Project.storage_bytes), 0))) or 0
    )
    return AdminStatsResponse(
        total_users=total_users,
        active_jobs=active_jobs,
        queued_jobs=queued_jobs,
        total_projects=total_projects,
        total_storage_bytes=total_storage_bytes,
        pipeline_mode=settings.mitogex_pipeline_mode,
    )


def list_admin_users(db: Session) -> AdminUsersResponse:
    users = list(db.scalars(select(User).order_by(User.created_at.desc())))
    counts_rows = db.execute(
        select(Project.owner_id, func.count(Project.id))
        .where(Project.owner_id.is_not(None))
        .group_by(Project.owner_id)
    ).all()
    counts = {owner_id: int(cnt) for owner_id, cnt in counts_rows}

    items = [
        AdminUserItem(
            id=u.id,
            email=u.email,
            full_name=u.full_name,
            role=u.role,
            is_active=u.is_active,
            quota_bytes=u.quota_bytes,
            used_bytes=u.used_bytes,
            max_concurrent_jobs=u.max_concurrent_jobs,
            project_count=counts.get(u.id, 0),
            created_at=u.created_at,
        )
        for u in users
    ]
    return AdminUsersResponse(items=items)


def update_admin_user(
    db: Session,
    user_id: str,
    payload: AdminUserUpdateRequest,
    acting_admin: User,
) -> AdminUserItem:
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )
    if target.id == acting_admin.id:
        if payload.role == "user":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Administrators cannot revoke their own admin role.",
            )
        if payload.is_active is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Administrators cannot deactivate their own account.",
            )

    if payload.role is not None:
        target.role = payload.role
    if payload.is_active is not None:
        target.is_active = payload.is_active
    if payload.quota_bytes is not None:
        target.quota_bytes = payload.quota_bytes
    if payload.max_concurrent_jobs is not None:
        target.max_concurrent_jobs = payload.max_concurrent_jobs

    db.add(target)
    db.commit()
    db.refresh(target)

    project_count = int(
        db.scalar(select(func.count(Project.id)).where(Project.owner_id == target.id)) or 0
    )
    return AdminUserItem(
        id=target.id,
        email=target.email,
        full_name=target.full_name,
        role=target.role,
        is_active=target.is_active,
        quota_bytes=target.quota_bytes,
        used_bytes=target.used_bytes,
        max_concurrent_jobs=target.max_concurrent_jobs,
        project_count=project_count,
        created_at=target.created_at,
    )


def list_admin_jobs(db: Session) -> AdminJobsResponse:
    rows = db.execute(
        select(PipelineRun, Project, User)
        .join(Project, PipelineRun.project_id == Project.id)
        .outerjoin(User, Project.owner_id == User.id)
        .order_by(PipelineRun.created_at.desc())
        .limit(200)
    ).all()

    items = [
        AdminJobItem(
            run_id=run.id,
            project_id=project.id,
            project_name=project.name,
            owner_email=owner.email if owner else None,
            status=run.status,
            mode=run.mode,
            compute_backend=getattr(run, "compute_backend", "local") or "local",
            accelerator=getattr(run, "accelerator", "cpu") or "cpu",
            slurm_job_id=getattr(run, "slurm_job_id", None),
            started_at=run.started_at,
            finished_at=run.finished_at,
            created_at=run.created_at,
            error_message=run.error_message,
        )
        for run, project, owner in rows
    ]
    return AdminJobsResponse(items=items)


def run_retention_cleanup(db: Session, settings: Settings) -> AdminCleanupResponse:
    now = utcnow()
    candidates = list(
        db.scalars(
            select(Project).where(
                Project.is_demo.is_(False),
                Project.expires_at.is_not(None),
            )
        )
    )

    deleted_ids: list[str] = []
    reclaimed_bytes = 0
    affected_owners: set[str] = set()

    for project in candidates:
        expires_at = project.expires_at
        if expires_at is None:
            continue
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at > now:
            continue

        # Skip projects with actively running jobs
        running = db.scalar(
            select(PipelineRun.id).where(
                PipelineRun.project_id == project.id,
                PipelineRun.status == "running",
            )
        )
        if running is not None:
            continue

        project_id = project.id
        owner_id = project.owner_id
        stored_bytes = project.storage_bytes

        db.delete(project)
        db.flush()

        disk_reclaimed = remove_project_directory(settings, project_id)
        reclaimed_bytes += max(disk_reclaimed, stored_bytes)
        deleted_ids.append(project_id)
        if owner_id:
            affected_owners.add(owner_id)

    for owner_id in affected_owners:
        recalculate_user_used_bytes(db, owner_id)

    db.commit()

    return AdminCleanupResponse(
        deleted_projects=len(deleted_ids),
        reclaimed_bytes=reclaimed_bytes,
        deleted_project_ids=deleted_ids,
    )
