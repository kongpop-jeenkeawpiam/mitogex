from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncGenerator
from datetime import timedelta
from typing import Any

from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings
from app.core.storage import (
    analyze_project_files,
    get_project_storage_dirs,
    remove_project_directory,
)
from app.db.base import utcnow
from app.db.session import SessionLocal
from app.models.job import PipelineRun, PipelineStep
from app.models.project import Project
from app.models.upload import ProjectFile
from app.models.user import User
from app.schemas.project import (
    PipelineRunDetail,
    PipelineStepOut,
    ProjectCreateRequest,
    ProjectDetail,
    ProjectListResponse,
    ProjectLogsResponse,
    ProjectStepsResponse,
    ProjectSummary,
    RunProjectRequest,
)
from app.services.auth_service import count_active_jobs_for_user, recalculate_user_used_bytes


def _safe_json_loads(raw: str | None) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def _discover_project_samples(db: Session, project: Project, settings: Settings) -> list[str]:
    file_samples = sorted(
        {
            f.sample_name
            for f in db.scalars(
                select(ProjectFile).where(ProjectFile.project_id == project.id)
            )
        }
    )
    if file_samples:
        return file_samples

    dirs = get_project_storage_dirs(settings, project.id)
    results_dir = dirs["results_dir"]
    if results_dir.exists():
        try:
            from app.pipeline.parsers import parse_project_summary

            summary = parse_project_summary(results_dir)
            samples = [
                s["name"]
                for s in summary.get("samples", [])
                if isinstance(s, dict) and s.get("name")
            ]
            if samples:
                return samples
        except Exception:
            pass
    return []


def serialize_run(run: PipelineRun) -> PipelineRunDetail:
    ordered_steps = sorted(run.steps, key=lambda s: s.order)
    return PipelineRunDetail(
        id=run.id,
        project_id=run.project_id,
        status=run.status,
        mode=run.mode,
        compute_backend=getattr(run, "compute_backend", "local") or "local",
        accelerator=getattr(run, "accelerator", "cpu") or "cpu",
        slurm_job_id=getattr(run, "slurm_job_id", None),
        parameters=_safe_json_loads(run.parameters_json),
        error_message=run.error_message,
        cancel_requested=run.cancel_requested,
        started_at=run.started_at,
        finished_at=run.finished_at,
        created_at=run.created_at,
        steps=[PipelineStepOut.model_validate(step) for step in ordered_steps],
    )


def serialize_project_summary(
    db: Session,
    project: Project,
    settings: Settings,
) -> ProjectSummary:
    samples = _discover_project_samples(db, project, settings)
    return ProjectSummary(
        id=project.id,
        name=project.name,
        description=project.description,
        is_demo=project.is_demo,
        input_type=project.input_type,
        mode=project.mode,
        status=project.status,
        storage_bytes=project.storage_bytes,
        sample_count=len(samples),
        expires_at=project.expires_at,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


def get_latest_run(db: Session, project_id: str) -> PipelineRun | None:
    stmt = (
        select(PipelineRun)
        .options(selectinload(PipelineRun.steps))
        .where(PipelineRun.project_id == project_id)
        .order_by(PipelineRun.created_at.desc())
        .limit(1)
    )
    return db.scalar(stmt)


def serialize_project_detail(
    db: Session,
    project: Project,
    settings: Settings,
) -> ProjectDetail:
    samples = _discover_project_samples(db, project, settings)
    latest_run = get_latest_run(db, project.id)
    run_detail = serialize_run(latest_run) if latest_run else None
    steps = run_detail.steps if run_detail else []

    return ProjectDetail(
        id=project.id,
        owner_id=project.owner_id,
        name=project.name,
        description=project.description,
        is_demo=project.is_demo,
        input_type=project.input_type,
        mode=project.mode,
        status=project.status,
        storage_bytes=project.storage_bytes,
        sample_count=len(samples),
        expires_at=project.expires_at,
        created_at=project.created_at,
        updated_at=project.updated_at,
        parameters=_safe_json_loads(project.parameters_json),
        samples=samples,
        latest_run=run_detail,
        steps=steps,
    )


def list_projects_for_user(
    db: Session,
    user: User,
    settings: Settings,
) -> ProjectListResponse:
    demo_project = db.scalar(select(Project).where(Project.is_demo.is_(True)).limit(1))
    user_projects = list(
        db.scalars(
            select(Project)
            .where(Project.owner_id == user.id, Project.is_demo.is_(False))
            .order_by(Project.updated_at.desc())
        )
    )
    items = [serialize_project_summary(db, p, settings) for p in user_projects]
    return ProjectListResponse(
        items=items,
        demo_project_id=demo_project.id if demo_project else None,
    )


def get_demo_project_detail(db: Session, settings: Settings) -> ProjectDetail:
    demo_project = db.scalar(select(Project).where(Project.is_demo.is_(True)).limit(1))
    if demo_project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Demo cohort is not initialized yet.",
        )
    return serialize_project_detail(db, demo_project, settings)


def create_project(
    db: Session,
    user: User,
    payload: ProjectCreateRequest,
    settings: Settings,
) -> ProjectDetail:
    expires_at = utcnow() + timedelta(days=settings.mitogex_retention_days)
    project = Project(
        owner_id=user.id,
        name=payload.name,
        description=payload.description.strip(),
        is_demo=False,
        input_type=payload.input_type,
        mode="quick",
        status="created",
        parameters_json="{}",
        storage_bytes=0,
        expires_at=expires_at,
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    get_project_storage_dirs(settings, project.id)
    return serialize_project_detail(db, project, settings)


def delete_project(
    db: Session,
    project: Project,
    settings: Settings,
) -> dict[str, bool]:
    if project.is_demo:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The built-in Demo Cohort cannot be deleted.",
        )

    owner_id = project.owner_id
    project_id = project.id

    # Mark any active runs cancelled before removing records
    active_runs = list(
        db.scalars(
            select(PipelineRun).where(
                PipelineRun.project_id == project_id,
                PipelineRun.status.in_(("queued", "running")),
            )
        )
    )
    for run in active_runs:
        run.cancel_requested = True
        run.status = "cancelled"
        run.finished_at = utcnow()

    db.delete(project)
    db.flush()

    if owner_id:
        recalculate_user_used_bytes(db, owner_id)
    db.commit()

    remove_project_directory(settings, project_id)
    return {"ok": True}


def start_pipeline_run(
    db: Session,
    project: Project,
    user: User,
    payload: RunProjectRequest,
    settings: Settings,
) -> PipelineRunDetail:
    if project.is_demo:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The built-in Demo Cohort is read-only. Create a new project to run analyses.",
        )

    existing_active = db.scalar(
        select(PipelineRun).where(
            PipelineRun.project_id == project.id,
            PipelineRun.status.in_(("queued", "running")),
        )
    )
    if existing_active is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A pipeline run is already queued or running for this project.",
        )

    active_count = count_active_jobs_for_user(db, user.id)
    if active_count >= user.max_concurrent_jobs:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Concurrent job limit reached ({user.max_concurrent_jobs}). "
                "Wait for an active run to finish or cancel it before launching a new run."
            ),
        )

    files = list(
        db.scalars(
            select(ProjectFile)
            .where(ProjectFile.project_id == project.id)
            .order_by(ProjectFile.filename)
        )
    )
    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload at least one paired FASTQ sample or BAM file before running.",
        )

    pairing = analyze_project_files(files)
    detected_type = pairing["detected_input_type"]
    if detected_type == "mixed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot run pipeline on mixed FASTQ and BAM files. Keep only one input type.",
        )
    if detected_type not in ("fastq", "bam"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No valid FASTQ or BAM files detected in this project.",
        )

    complete_samples = [s for s in pairing["samples"] if s["complete"]]
    if not complete_samples:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "No complete samples found. Ensure paired-end FASTQ files include both "
                "R1 and R2 mates, or upload valid .bam files."
            ),
        )

    from app.pipeline.definitions import PipelineParameters, resolve_steps
    from app.pipeline.tasks import dispatch_pipeline_run

    try:
        validated_params = PipelineParameters(**(payload.parameters or {}))
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.errors(),
        ) from exc

    # Strictly enforce hardware capabilities in real mode (never claim an option applies if unavailable)
    if settings.mitogex_pipeline_mode.strip().lower() == "real":
        if validated_params.compute_backend == "slurm" and not (
            settings.slurm_ssh_host.strip() and settings.slurm_ssh_user.strip()
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Slurm workstation backend is not configured on this server.",
            )
        if validated_params.accelerator == "parabricks" and not settings.parabricks_enabled:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="NVIDIA Parabricks GPU acceleration is not enabled on this server.",
            )

    step_plan = resolve_steps(
        params=validated_params,
        input_type=detected_type,
        sample_count=len(complete_samples),
    )

    params_json = validated_params.model_dump_json()
    run = PipelineRun(
        project_id=project.id,
        triggered_by=user.id,
        status="queued",
        mode=validated_params.mode,
        compute_backend=validated_params.compute_backend,
        accelerator=validated_params.accelerator,
        slurm_job_id=None,
        parameters_json=params_json,
        cancel_requested=False,
    )
    db.add(run)
    db.flush()

    for idx, step_def in enumerate(step_plan, start=1):
        enabled = bool(step_def.get("enabled", True))
        step_row = PipelineStep(
            run_id=run.id,
            order=int(step_def.get("order", idx)),
            key=str(step_def["key"]),
            label=str(step_def["label"]),
            status="pending" if enabled else "skipped",
            skip_reason=step_def.get("skip_reason") if not enabled else None,
            message=step_def.get("skip_reason") if not enabled else None,
            log_offset=0,
        )
        db.add(step_row)

    project.input_type = detected_type
    project.mode = validated_params.mode
    project.parameters_json = params_json
    project.status = "queued"
    db.add(project)
    db.commit()

    # Clear old log file before starting new run
    dirs = get_project_storage_dirs(settings, project.id)
    log_path = dirs["logs_dir"] / "pipeline.log"
    log_path.write_text("", encoding="utf-8")

    task_id = dispatch_pipeline_run(project.id, run.id)
    if task_id:
        run_fresh = db.get(PipelineRun, run.id)
        if run_fresh is not None:
            run_fresh.celery_task_id = str(task_id)
            db.add(run_fresh)
            db.commit()

    reloaded = db.scalar(
        select(PipelineRun)
        .options(selectinload(PipelineRun.steps))
        .where(PipelineRun.id == run.id)
    )
    return serialize_run(reloaded or run)


def cancel_pipeline_run(
    db: Session,
    project: Project,
    settings: Settings | None = None,
) -> PipelineRunDetail:
    latest_run = get_latest_run(db, project.id)
    if latest_run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No pipeline run found for this project.",
        )

    if latest_run.status in ("completed", "failed", "cancelled"):
        return serialize_run(latest_run)

    # Best-effort remote scancel when running on a real Slurm workstation
    if (
        settings is not None
        and settings.mitogex_pipeline_mode.strip().lower() == "real"
        and getattr(latest_run, "compute_backend", "local") == "slurm"
        and getattr(latest_run, "slurm_job_id", None)
    ):
        try:
            from app.pipeline.slurm_backend import SlurmBackend
            from app.services.admin_service import build_slurm_config

            SlurmBackend(build_slurm_config(settings)).cancel(str(latest_run.slurm_job_id))
        except Exception:
            pass

    latest_run.cancel_requested = True
    now = utcnow()
    if latest_run.status == "queued":
        latest_run.status = "cancelled"
        latest_run.finished_at = now
        project.status = "cancelled"
        for step in latest_run.steps:
            if step.status == "pending":
                step.status = "cancelled"
                step.finished_at = now
    else:
        # Running job: mark cancel_requested and update state gracefully
        latest_run.status = "cancelled"
        latest_run.finished_at = now
        project.status = "cancelled"
        for step in latest_run.steps:
            if step.status in ("pending", "running"):
                step.status = "cancelled"
                step.finished_at = now

    db.add(latest_run)
    db.add(project)
    db.commit()

    refreshed = get_latest_run(db, project.id)
    return serialize_run(refreshed or latest_run)


def get_project_steps(db: Session, project: Project) -> ProjectStepsResponse:
    latest_run = get_latest_run(db, project.id)
    run_detail = serialize_run(latest_run) if latest_run else None
    return ProjectStepsResponse(
        project_id=project.id,
        project_status=project.status,
        run=run_detail,
        steps=run_detail.steps if run_detail else [],
    )


def read_project_logs(
    db: Session,
    project: Project,
    offset: int,
    limit: int,
    settings: Settings,
) -> ProjectLogsResponse:
    dirs = get_project_storage_dirs(settings, project.id)
    log_path = dirs["logs_dir"] / "pipeline.log"
    if not log_path.exists():
        lines: list[str] = []
    else:
        lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()

    safe_offset = max(0, offset)
    safe_limit = max(1, min(limit, 5000))
    sliced = lines[safe_offset : safe_offset + safe_limit]

    latest_run = get_latest_run(db, project.id)
    run_status = latest_run.status if latest_run else project.status

    return ProjectLogsResponse(
        project_id=project.id,
        offset=safe_offset,
        next_offset=safe_offset + len(sliced),
        total_lines=len(lines),
        lines=sliced,
        status=run_status,
    )


def _format_sse(event_name: str, data: Any) -> str:
    payload = json.dumps(data, default=str)
    return f"event: {event_name}\ndata: {payload}\n\n"


async def stream_project_events(
    project_id: str,
    settings: Settings,
    poll_interval: float = 0.4,
    max_idle_seconds: float = 3600.0,
) -> AsyncGenerator[str, None]:
    """Yield SSE step, log, and done events for a project's latest pipeline run."""
    dirs = get_project_storage_dirs(settings, project_id)
    log_path = dirs["logs_dir"] / "pipeline.log"

    sent_log_offset = 0
    last_step_snapshot: dict[str, tuple[str, str | None]] = {}
    elapsed = 0.0

    while elapsed <= max_idle_seconds:
        with SessionLocal() as db:
            project = db.get(Project, project_id)
            if project is None:
                yield _format_sse("done", {"status": "not_found"})
                return
            latest_run = get_latest_run(db, project_id)
            run_status = latest_run.status if latest_run else project.status
            steps_payload = (
                [PipelineStepOut.model_validate(s).model_dump(mode="json") for s in latest_run.steps]
                if latest_run
                else []
            )

        for step_dict in steps_payload:
            sig = (step_dict["status"], step_dict.get("message"))
            if last_step_snapshot.get(step_dict["key"]) != sig:
                last_step_snapshot[step_dict["key"]] = sig
                yield _format_sse("step", step_dict)

        if log_path.exists():
            all_lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
            if len(all_lines) > sent_log_offset:
                for idx in range(sent_log_offset, len(all_lines)):
                    yield _format_sse("log", {"line_no": idx + 1, "line": all_lines[idx]})
                sent_log_offset = len(all_lines)

        if run_status in ("completed", "failed", "cancelled", "created", "ready"):
            yield _format_sse(
                "done",
                {
                    "project_id": project_id,
                    "status": run_status,
                    "total_lines": sent_log_offset,
                },
            )
            return

        await asyncio.sleep(poll_interval)
        elapsed += poll_interval

    yield _format_sse("done", {"project_id": project_id, "status": "timeout"})
