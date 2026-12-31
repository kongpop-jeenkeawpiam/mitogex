"""Celery tasks and local-thread dispatch helper for running pipelines and cleaning expired projects."""

from __future__ import annotations

import json
import logging
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.pipeline.celery_app import celery_app
from app.pipeline.definitions import PipelineParameters
from app.pipeline.orchestrator import PipelineOrchestrator
from app.pipeline.parabricks import ParabricksConfig
from app.pipeline.slurm_backend import SlurmBackend, SlurmConfig
from app.pipeline.workspace import WorkspaceManager

logger = logging.getLogger(__name__)

_THREAD_LOCK = threading.Lock()
_ACTIVE_THREADS: dict[str, threading.Thread] = {}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _load_runtime_settings() -> tuple[Path, Path, str, SlurmConfig, ParabricksConfig]:
    """Load data_root, mitogex_root, pipeline_mode, SlurmConfig, and ParabricksConfig lazily."""
    try:
        from app.core.config import get_settings

        settings = get_settings()
        data_root = Path(getattr(settings, "data_path", os.getenv("MITOGEX_DATA_DIR", "./data")))
        mitogex_root = Path(getattr(settings, "mitogex_root_path", os.getenv("MITOGEX_ROOT_DIR", ".")))
        mode = str(getattr(settings, "mitogex_pipeline_mode", os.getenv("MITOGEX_PIPELINE_MODE", "mock")))
        pb_cfg = ParabricksConfig(
            enabled=bool(getattr(settings, "parabricks_enabled", False)),
            runtime=str(getattr(settings, "parabricks_runtime", "apptainer")),  # type: ignore[arg-type]
            image=str(
                getattr(
                    settings,
                    "parabricks_image",
                    "nvcr.io/nvidia/clara/clara-parabricks:4.3.1-1",
                )
            ),
            num_gpus=int(getattr(settings, "parabricks_num_gpus", 1)),
        )
        slurm_cfg = SlurmConfig(
            ssh_host=str(getattr(settings, "slurm_ssh_host", "")),
            ssh_port=int(getattr(settings, "slurm_ssh_port", 22)),
            ssh_user=str(getattr(settings, "slurm_ssh_user", "")),
            ssh_key_path=str(getattr(settings, "slurm_ssh_key_path", "")),
            partition=str(getattr(settings, "slurm_partition", "cpu")),
            gpu_partition=str(getattr(settings, "slurm_gpu_partition", "gpu")),
            account=str(getattr(settings, "slurm_account", "")),
            storage_mode=str(getattr(settings, "slurm_storage_mode", "shared")),  # type: ignore[arg-type]
            local_data_root=data_root,
            remote_workdir=str(getattr(settings, "slurm_remote_workdir", "/data/mitogex")),
            remote_mitogex_root=str(getattr(settings, "slurm_remote_mitogex_root", "/opt/mitogex")),
            time_limit=str(getattr(settings, "slurm_time_limit", "12:00:00")),
            max_cpus=int(getattr(settings, "slurm_max_cpus", 64)),
            max_memory_gb=int(getattr(settings, "slurm_max_memory_gb", 256)),
            max_gpus=int(getattr(settings, "slurm_max_gpus", 4)),
            parabricks=pb_cfg,
        )
        return data_root, mitogex_root, mode, slurm_cfg, pb_cfg
    except Exception:
        data_root = Path(os.getenv("MITOGEX_DATA_DIR", "./data"))
        pb_cfg = ParabricksConfig(enabled=os.getenv("PARABRICKS_ENABLED", "false").lower() == "true")
        slurm_cfg = SlurmConfig(
            ssh_host=os.getenv("SLURM_SSH_HOST", ""),
            ssh_user=os.getenv("SLURM_SSH_USER", ""),
            local_data_root=data_root,
            parabricks=pb_cfg,
        )
        return (
            data_root,
            Path(os.getenv("MITOGEX_ROOT_DIR", ".")),
            os.getenv("MITOGEX_PIPELINE_MODE", "mock"),
            slurm_cfg,
            pb_cfg,
        )


def _should_use_local_thread() -> bool:
    try:
        from app.core.config import get_settings

        settings = get_settings()
        if bool(getattr(settings, "celery_task_always_eager", False)):
            return True
        if not str(getattr(settings, "redis_url", "") or "").strip():
            return True
    except Exception:
        pass

    eager_env = os.getenv("CELERY_TASK_ALWAYS_EAGER")
    if eager_env is not None:
        return eager_env.strip().lower() in {"1", "true", "yes", "on"}
    if not os.getenv("REDIS_URL", "").strip():
        return True
    return bool(celery_app.conf.task_always_eager)


@celery_app.task(name="app.pipeline.tasks.run_pipeline_task", bind=True)
def run_pipeline_task(self: Any, project_id: str, run_id: str) -> dict[str, Any]:
    """Execute a queued PipelineRun and persist real-time step statuses to the database."""
    from app.db.session import SessionLocal
    from app.models.job import PipelineRun, PipelineStep
    from app.models.project import Project
    from app.models.upload import ProjectFile

    data_root, mitogex_root, pipeline_mode, slurm_cfg, pb_cfg = _load_runtime_settings()
    workspace_manager = WorkspaceManager(data_root=data_root, mitogex_root=mitogex_root)
    orchestrator = PipelineOrchestrator(
        workspace_manager=workspace_manager,
        mode=pipeline_mode,
        slurm_config=slurm_cfg,
        parabricks_config=pb_cfg,
    )

    db = SessionLocal()
    try:
        project = db.get(Project, project_id)
        run = db.get(PipelineRun, run_id)
        if project is None or run is None:
            logger.error("Missing project (%s) or run (%s) for pipeline task.", project_id, run_id)
            return {"status": "failed", "error": "Project or PipelineRun not found."}

        if run.status in {"cancelled", "completed"}:
            return {"status": run.status, "project_id": project_id, "run_id": run_id}

        raw_params = run.parameters_json or project.parameters_json or "{}"
        if isinstance(raw_params, str):
            try:
                parsed_params = json.loads(raw_params) if raw_params.strip() else {}
            except json.JSONDecodeError:
                parsed_params = {}
        elif isinstance(raw_params, dict):
            parsed_params = raw_params
        else:
            parsed_params = {}

        params = PipelineParameters.model_validate(parsed_params)

        # Collect uploaded sample names if present in DB
        file_rows = (
            db.query(ProjectFile)
            .filter(ProjectFile.project_id == project_id)
            .all()
        )
        db_samples = sorted({row.sample_name for row in file_rows if getattr(row, "sample_name", None)})

        now = _utcnow()
        run.status = "running"
        run.started_at = run.started_at or now
        project.status = "running"
        db.commit()

        log_line_counter = [0]

        def on_log(_line: str) -> None:
            log_line_counter[0] += 1

        def on_step_update(step_key: str, status: str, message: str | None) -> None:
            step_db = SessionLocal()
            try:
                step = (
                    step_db.query(PipelineStep)
                    .filter(PipelineStep.run_id == run_id, PipelineStep.key == step_key)
                    .first()
                )
                if step is None:
                    return
                ts = _utcnow()
                step.status = status
                if status == "running":
                    step.started_at = step.started_at or ts
                    if hasattr(step, "log_offset"):
                        step.log_offset = log_line_counter[0]
                elif status in {"completed", "failed", "cancelled", "skipped"}:
                    step.finished_at = ts
                if message is not None:
                    if status == "skipped" and hasattr(step, "skip_reason"):
                        step.skip_reason = message
                    if hasattr(step, "message"):
                        step.message = message
                step_db.commit()
            except Exception:
                step_db.rollback()
                logger.exception("Failed updating step %s for run %s", step_key, run_id)
            finally:
                step_db.close()

        def is_cancelled() -> bool:
            check_db = SessionLocal()
            try:
                current = check_db.get(PipelineRun, run_id)
                if current is None:
                    return True
                return bool(getattr(current, "cancel_requested", False)) or current.status in {
                    "cancelled",
                    "cancelling",
                }
            finally:
                check_db.close()

        def on_slurm_job_id(slurm_job_id: str) -> None:
            job_db = SessionLocal()
            try:
                current = job_db.get(PipelineRun, run_id)
                if current is not None and hasattr(current, "slurm_job_id"):
                    current.slurm_job_id = slurm_job_id
                    job_db.commit()
            except Exception:
                job_db.rollback()
            finally:
                job_db.close()

        result = orchestrator.run_project(
            project_id=project_id,
            project_name=project.name,
            input_type=project.input_type or "auto",
            params=params,
            on_step_update=on_step_update,
            on_log=on_log,
            is_cancelled=is_cancelled,
            samples=db_samples or None,
            on_slurm_job_id=on_slurm_job_id,
        )

        # Refresh and persist final statuses
        db.expire_all()
        run = db.get(PipelineRun, run_id)
        project = db.get(Project, project_id)
        final_status = result.get("status", "failed")
        finished = _utcnow()

        if run is not None:
            run.status = final_status
            run.finished_at = finished
            if result.get("error") and hasattr(run, "error_message"):
                run.error_message = str(result["error"])
        if project is not None:
            project.status = final_status
            if hasattr(project, "storage_bytes"):
                project.storage_bytes = workspace_manager.get_workspace_size(project_id)
        db.commit()
        return result
    except Exception as exc:
        logger.exception("Unhandled error executing pipeline run %s", run_id)
        try:
            db.rollback()
            run = db.get(PipelineRun, run_id)
            project = db.get(Project, project_id)
            if run is not None:
                run.status = "failed"
                run.finished_at = _utcnow()
                if hasattr(run, "error_message"):
                    run.error_message = str(exc)
            if project is not None:
                project.status = "failed"
            db.commit()
        except Exception:
            db.rollback()
        return {"status": "failed", "project_id": project_id, "run_id": run_id, "error": str(exc)}
    finally:
        db.close()


@celery_app.task(name="app.pipeline.tasks.cleanup_expired_projects_task")
def cleanup_expired_projects_task() -> dict[str, Any]:
    """Delete expired non-demo projects and reclaim their isolated workspace storage."""
    from app.db.session import SessionLocal
    from app.models.project import Project

    data_root, mitogex_root, _, _, _ = _load_runtime_settings()
    workspace_manager = WorkspaceManager(data_root=data_root, mitogex_root=mitogex_root)

    db = SessionLocal()
    deleted_count = 0
    reclaimed_bytes = 0
    try:
        now = _utcnow()
        expired_projects = (
            db.query(Project)
            .filter(
                Project.is_demo.is_(False),
                Project.expires_at.is_not(None),
                Project.expires_at < now,
            )
            .all()
        )
        for project in expired_projects:
            pid = str(project.id)
            try:
                reclaimed_bytes += workspace_manager.cleanup_project_workspace(pid)
            except Exception as exc:
                logger.warning("Failed removing workspace for expired project %s: %s", pid, exc)
            db.delete(project)
            deleted_count += 1
        db.commit()
        return {
            "deleted_projects": deleted_count,
            "reclaimed_bytes": reclaimed_bytes,
        }
    except Exception as exc:
        db.rollback()
        logger.exception("Expired project cleanup failed: %s", exc)
        return {
            "deleted_projects": deleted_count,
            "reclaimed_bytes": reclaimed_bytes,
            "error": str(exc),
        }
    finally:
        db.close()


def _spawn_local_thread(project_id: str, run_id: str) -> str:
    task_id = f"local-{run_id}"

    def _target() -> None:
        try:
            run_pipeline_task.run(project_id, run_id)
        finally:
            with _THREAD_LOCK:
                _ACTIVE_THREADS.pop(run_id, None)

    thread = threading.Thread(
        target=_target,
        name=f"mitogex-run-{run_id[:8]}",
        daemon=True,
    )
    with _THREAD_LOCK:
        _ACTIVE_THREADS[run_id] = thread
    thread.start()
    return task_id


def dispatch_pipeline_run(project_id: str, run_id: str) -> str:
    """Dispatch a pipeline run to Celery (Redis) or a managed background thread in eager/local mode."""
    if _should_use_local_thread():
        return _spawn_local_thread(project_id, run_id)

    try:
        async_result = run_pipeline_task.delay(project_id, run_id)
        return str(async_result.id)
    except Exception as exc:
        logger.warning(
            "Celery broker dispatch failed (%s); falling back to managed local background thread.",
            exc,
        )
        return _spawn_local_thread(project_id, run_id)
