from __future__ import annotations

import json
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import hash_password
from app.core.storage import compute_directory_size, get_project_storage_dirs
from app.db.base import utcnow
from app.models.job import PipelineRun, PipelineStep
from app.models.project import Project
from app.models.user import User

logger = logging.getLogger(__name__)

DEMO_PROJECT_NAME = "MitoGEx Demo Cohort"
DEMO_PROJECT_DESCRIPTION = (
    "Pre-computed 6-sample human mitochondrial genome cohort (GRCh38 rCRS) "
    "featuring classic MELAS, LHON, and MERRF variants, MitImpact 3.1.3 predictors, "
    "Haplogrep 3 classifications, QC reports, and an IQ-TREE 2 phylogeny."
)


def ensure_bootstrap_admin(db: Session, settings: Settings) -> User | None:
    email = settings.mitogex_admin_email.strip().lower()
    password = settings.mitogex_admin_password
    if not email or not password:
        return None

    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        if existing.role != "admin":
            existing.role = "admin"
            db.add(existing)
            db.commit()
        return existing

    admin = User(
        email=email,
        password_hash=hash_password(password),
        full_name=settings.mitogex_admin_name,
        role="admin",
        is_active=True,
        quota_bytes=settings.mitogex_default_quota_bytes * 5,
        used_bytes=0,
        max_concurrent_jobs=max(settings.mitogex_max_concurrent_jobs, 8),
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    return admin


def ensure_demo_project(db: Session, settings: Settings) -> Project:
    demo = db.scalar(select(Project).where(Project.is_demo.is_(True)).limit(1))
    now = utcnow()

    if demo is None:
        default_params = {
            "mode": "quick",
            "qc_tool": "fastp",
            "threads": 4,
            "enable_fastp": True,
            "enable_fastqc": False,
        }
        demo = Project(
            owner_id=None,
            name=DEMO_PROJECT_NAME,
            description=DEMO_PROJECT_DESCRIPTION,
            is_demo=True,
            input_type="fastq",
            mode="quick",
            status="completed",
            parameters_json=json.dumps(default_params),
            storage_bytes=0,
            expires_at=None,
        )
        db.add(demo)
        db.commit()
        db.refresh(demo)

    dirs = get_project_storage_dirs(settings, demo.id)
    results_dir = dirs["results_dir"]
    logs_dir = dirs["logs_dir"]

    has_results = any(results_dir.rglob("*multianno_clean.txt"))
    if not has_results:
        try:
            from app.pipeline.mock_data import generate_demo_results

            generate_demo_results(
                results_dir=results_dir,
                logs_dir=logs_dir,
                project_name=demo.name,
            )
        except Exception as exc:
            logger.warning("Could not generate demo results during startup: %s", exc)

    existing_run = db.scalar(
        select(PipelineRun).where(PipelineRun.project_id == demo.id).limit(1)
    )
    if existing_run is None:
        run = PipelineRun(
            project_id=demo.id,
            triggered_by=None,
            status="completed",
            mode="quick",
            parameters_json=demo.parameters_json,
            started_at=now,
            finished_at=now,
        )
        db.add(run)
        db.flush()

        try:
            from app.pipeline.definitions import PIPELINE_STEPS

            step_defs = PIPELINE_STEPS
        except Exception:
            step_defs = [
                {"order": 1, "key": "qc", "label": "Quality control"},
                {"order": 2, "key": "alignment", "label": "Alignment"},
                {"order": 3, "key": "sort_markdup", "label": "Sort and mark duplicates"},
                {"order": 4, "key": "alignment_quality", "label": "Alignment quality"},
                {"order": 5, "key": "variant_calling", "label": "Variant calling"},
                {"order": 6, "key": "annotation", "label": "Annotation"},
                {"order": 7, "key": "haplogroups", "label": "Haplogroups"},
                {"order": 8, "key": "phylogenetic_tree", "label": "Phylogenetic tree"},
                {"order": 9, "key": "contamination", "label": "Contamination"},
            ]

        for idx, step_def in enumerate(step_defs, start=1):
            db.add(
                PipelineStep(
                    run_id=run.id,
                    order=int(step_def.get("order", idx)),
                    key=str(step_def["key"]),
                    label=str(step_def["label"]),
                    status="completed",
                    started_at=now,
                    finished_at=now,
                )
            )

    demo.storage_bytes = compute_directory_size(dirs["project_dir"])
    demo.status = "completed"
    db.add(demo)
    db.commit()
    db.refresh(demo)
    return demo


def seed_bootstrap_data(db: Session, settings: Settings) -> None:
    ensure_bootstrap_admin(db, settings)
    ensure_demo_project(db, settings)
