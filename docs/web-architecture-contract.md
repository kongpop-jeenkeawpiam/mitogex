# MitoGEx Public Multi-User Web Platform — Architecture & API Contract

This document is the single source of truth shared across all implementation workers (`backend-api`, `pipeline-engine`, `frontend-app`). Every endpoint, JSON payload, database table, and workspace path MUST match this contract.

---

## 1. Repository Layout (Web-First Monorepo)

```text
mitogex/
├── backend/
│   ├── pyproject.toml
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── alembic/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                  # FastAPI app, CORS, security headers, lifespan, demo seeder
│   │   ├── core/
│   │   │   ├── config.py            # Pydantic Settings (DB, Redis, JWT, quotas, MITOGEX_PIPELINE_MODE)
│   │   │   ├── security.py          # Password hashing (bcrypt/argon2), JWT access/refresh, CSRF, rate limit
│   │   │   └── storage.py           # Safe path resolution, quota checks, retention cleanup
│   │   ├── db/
│   │   │   ├── base.py
│   │   │   └── session.py           # SQLAlchemy 2.0 Engine/SessionLocal (PostgreSQL + SQLite test support)
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── user.py              # User (role: user|admin, quota_bytes, max_concurrent_jobs, is_active)
│   │   │   ├── project.py           # Project (owner_id, is_demo, input_type, mode, status, parameters_json, expires_at)
│   │   │   ├── upload.py            # UploadSession (chunked resumable uploads), ProjectFile (paired R1/R2 or BAM)
│   │   │   ├── job.py               # PipelineRun, PipelineStep (order, key, label, status, started_at, finished_at, log_offset)
│   │   │   └── share.py             # ShareLink (token, project_id, created_by, expires_at, revoked_at)
│   │   ├── schemas/                 # Pydantic v2 request/response schemas
│   │   ├── services/                # Auth, Upload, Project, Share, Admin, PubMed proxy, Export ZIP/CSV/XLSX
│   │   ├── api/
│   │   │   ├── deps.py              # get_db, get_current_user, get_optional_user, require_admin
│   │   │   └── routes/
│   │   │       ├── health.py        # GET /api/health
│   │   │       ├── auth.py          # /api/auth/*
│   │   │       ├── uploads.py       # /api/projects/{project_id}/uploads/*
│   │   │       ├── projects.py      # /api/projects/* (CRUD, demo, run, cancel, logs SSE, steps)
│   │   │       ├── results.py       # /api/projects/{project_id}/results/* (summary, variants, haplogroup, tree, reports iframe proxy, exports)
│   │   │       ├── shares.py        # /api/projects/{project_id}/shares + public /api/share/{token}/*
│   │   │       ├── pubmed.py        # GET /api/pubmed/{pmid} (cached NCBI E-utilities proxy)
│   │   │       └── admin.py         # /api/admin/* (users, quotas, jobs, cleanup trigger, system stats)
│   │   └── pipeline/                # OWNED BY pipeline-engine worker
│   │       ├── __init__.py
│   │       ├── celery_app.py        # Celery app (Redis broker/backend + eager local mode)
│   │       ├── workspace.py         # Isolated per-project workspace builder (symlinks Software/, isolated Results/, Logs/, file_log/)
│   │       ├── definitions.py       # Canonical 9 pipeline steps, dependencies, Quick & Advanced parameter validation
│   │       ├── orchestrator.py      # Runs real scripts/tools OR realistic mock pipeline (MITOGEX_PIPELINE_MODE=real|mock)
│   │       ├── parsers.py           # Parses ANNOVAR/MitImpact TSV, Haplogrep3 TSV+QC, Phylotree YAML, Newick tree, QC report discovery
│   │       ├── mock_data.py         # Realistic human mtDNA fixture generator (demo cohort + mock runs)
│   │       └── tasks.py             # Celery tasks: run_pipeline_task, cleanup_expired_projects_task
│   └── tests/
├── frontend/                        # OWNED BY frontend-app worker
│   ├── package.json
│   ├── vite.config.ts
│   ├── tsconfig.json
│   ├── index.html
│   ├── public/
│   │   ├── fonts/                   # FiraSans-Regular/Medium/Bold.ttf
│   │   └── images/                  # mitogex.png, mitogex-logo.png
│   └── src/
├── scripts/                         # Existing bioinformatics Bash/Python/WDL scripts (contract preserved, bugs fixed)
├── docker/                          # Web-first Dockerfiles (api, worker, frontend/nginx)
├── docker-compose.yml               # postgres, redis, api, worker, beat, frontend (nginx reverse proxy)
├── desktop/                         # Desktop app (Java Swing/JavaFX), runs locally without this platform
├── DESIGN.md                        # Route-map design system documentation
└── docs/
```

---

## 2. Shared Interface Contract Between `backend-api` and `pipeline-engine`

`pipeline-engine` provides the following exact Python exports in `backend/app/pipeline/`:

1. **`app.pipeline.definitions`**:
   - `PIPELINE_STEPS: list[dict]` — ordered list of canonical steps:
     1. `qc` — `"Quality control"` (FastQC / fastp + MultiQC)
     2. `alignment` — `"Alignment"` (BWA-MEM)
     3. `sort_markdup` — `"Sort and mark duplicates"` (Picard AddOrReplaceReadGroups + samtools index)
     4. `alignment_quality` — `"Alignment quality"` (Qualimap 2 + Multi-Sample QC)
     5. `variant_calling` — `"Variant calling"` (GATK Mutect2 via Cromwell WDL)
     6. `annotation` — `"Annotation"` (ANNOVAR + MitImpact 3.1.3 + heteroplasmy)
     7. `haplogroups` — `"Haplogroups"` (Haplogrep 3)
     8. `phylogenetic_tree` — `"Phylogenetic tree"` (IQ-TREE 2 + tree visualization)
     9. `contamination` — `"Contamination"` (HaploCheck)
   - `PipelineParameters(BaseModel)` — Pydantic model for Quick and Advanced parameters:
     - `mode: Literal["quick", "advanced"] = "quick"`
     - `qc_tool: Literal["fastp", "fastqc"] = "fastp"`
     - `threads: int = Field(default=4, ge=1, le=64)`
     - `enable_fastqc: bool = False`
     - `fastqc_threads: int = Field(default=4, ge=1, le=64)`
     - `enable_fastp: bool = True`
     - `fastp_threads: int = Field(default=4, ge=1, le=64)`
     - `fastp_quality_phred: int = Field(default=15, ge=0, le=40)`
     - `fastp_unqualified_percent_limit: int = Field(default=40, ge=0, le=100)`
     - `fastp_length_required: int = Field(default=15, ge=1, le=500)`
     - `enable_bwa: bool = True`
     - `bwa_threads: int = Field(default=4, ge=1, le=64)`
     - `bwa_min_score: int = Field(default=30, ge=1, le=200)`
     - `enable_sort_markdup: bool = True`
     - `gatk_memory_gb: int = Field(default=8, ge=2, le=128)`
     - `enable_qualimap: bool = True`
     - `qualimap_threads: int = Field(default=4, ge=1, le=64)`
     - `enable_mutect2: bool = True`
     - `enable_mitimpact: bool = True`
     - `enable_haplogrep: bool = True`
     - `enable_phylogenetic: bool = True`
     - `enable_haplocheck: bool = True`
   - `resolve_steps(params: PipelineParameters, input_type: str, sample_count: int) -> list[dict]` — returns step plan with `enabled`, `skip_reason` (e.g. BAM skips QC & Alignment; <3 samples skips Phylogenetic Tree; Mutect2 disabled disables downstream tools).

2. **`app.pipeline.workspace`**:
   - `WorkspaceManager(data_root: Path, mitogex_root: Path)`:
     - `get_project_dir(project_id: str) -> Path`
     - `get_uploads_dir(project_id: str) -> Path`
     - `get_results_dir(project_id: str) -> Path`
     - `get_logs_dir(project_id: str) -> Path`
     - `prepare_job_workspace(project_id: str) -> Path` — creates isolated workspace keeping `Results/`, `Logs/`, `Software/file_log/` and symlinking read-only `Software/` tools & `scripts/`.
     - `safe_resolve_result_file(project_id: str, relative_path: str) -> Path` — prevents path traversal.

3. **`app.pipeline.orchestrator`**:
   - `PipelineOrchestrator(workspace_manager: WorkspaceManager, mode: str = "mock")`:
     - `run_project(project_id: str, project_name: str, input_type: str, params: PipelineParameters, on_step_update: Callable, on_log: Callable) -> dict`
     - Writes all log lines to `<project_dir>/Logs/pipeline.log` and calls `on_log(line)` and `on_step_update(step_key, status, message)`.

4. **`app.pipeline.parsers`**:
   - `parse_project_summary(results_dir: Path) -> dict`
   - `parse_sample_variants(results_dir: Path, sample_name: str) -> list[dict]`
   - `parse_haplogroups(results_dir: Path, tree_yaml_path: Path | None = None) -> dict`
   - `parse_phylogenetic_tree(results_dir: Path) -> dict`
   - `list_third_party_reports(results_dir: Path, sample_name: str | None = None) -> dict`
   - `list_downloadable_artifacts(results_dir: Path) -> list[dict]`

5. **`app.pipeline.mock_data`**:
   - `generate_demo_results(results_dir: Path, logs_dir: Path, project_name: str = "Demo Cohort", samples: list[str] | None = None) -> None`
   - Generates a complete, realistic 6-sample human mtDNA dataset (`TEST65015`..`TEST65020`) with authentic rCRS coordinates (e.g. `73`, `263`, `3243` MELAS, `3460` LHON, `4769`, `7028`, `8344` MERRF, `8860`, `11778` LHON, `13708`, `15326`), full MitImpact 3.1.3 predictor columns, Haplogrep3 `.txt` + `.qc.txt` + `.fasta`, IQ-TREE `.fasta.contree` Newick tree, and realistic minimal HTML files for MultiQC, Fastp, FastQC, Qualimap single & multi-sample so EVERY tab and iframe works out of the box!

6. **`app.pipeline.tasks`**:
   - `dispatch_pipeline_run(project_id: str, run_id: str) -> str` — dispatches to Celery if Redis is configured, or runs in a managed background thread when `CELERY_TASK_ALWAYS_EAGER=true` / local mode.

---

## 3. REST API Contract (JSON)

Base prefix: `/api`

### Auth (`/api/auth`)
- `POST /api/auth/register` — `{ email, password, full_name }` -> `201 { user, access_token }` (sets HttpOnly refresh cookie)
- `POST /api/auth/login` — `{ email, password }` -> `200 { user, access_token }` (sets HttpOnly refresh cookie)
- `POST /api/auth/refresh` — uses refresh cookie -> `200 { access_token, user }`
- `POST /api/auth/logout` — clears cookie -> `200 { ok: true }`
- `GET /api/auth/me` — returns `{ user, quota: { used_bytes, quota_bytes, active_jobs, max_concurrent_jobs, retention_days } }`

### Projects & Pipeline Runs (`/api/projects`)
- `GET /api/projects` — lists current user's projects + demo project flag (`{ items: ProjectSummary[], demo_project_id: str }`)
- `GET /api/projects/demo` — public (no auth required!) returns the seeded Demo Project detail, steps, and samples
- `POST /api/projects` — `{ name, description?, input_type?: "fastq"|"bam"|"auto" }` -> `201 ProjectDetail`
- `GET /api/projects/{project_id}` — returns `ProjectDetail` (works without auth if `project.is_demo == True`)
- `DELETE /api/projects/{project_id}` — deletes project & reclaims storage quota
- `POST /api/projects/{project_id}/run` — `{ parameters: PipelineParameters }` -> `202 PipelineRunDetail`
- `POST /api/projects/{project_id}/cancel` — cancels active run -> `200 PipelineRunDetail`
- `GET /api/projects/{project_id}/steps` — returns latest run & 9-step route-map statuses
- `GET /api/projects/{project_id}/logs` — returns log lines (`?offset=0&limit=500`)
- `GET /api/projects/{project_id}/logs/stream` — `text/event-stream` (SSE) streaming `step` and `log` and `done` events in real time

### Resumable Chunked Uploads (`/api/projects/{project_id}/uploads`)
- `POST /api/projects/{project_id}/uploads/init` — `{ filename, total_size, chunk_size?, sha256? }` -> `201 { upload_id, chunk_size, uploaded_bytes, status }` (validates extension `.fastq.gz`, `.fastq`, `.fq.gz`, `.fq`, `.bam`, `.bai` and user storage quota)
- `PUT /api/projects/{project_id}/uploads/{upload_id}/chunk` — query `?offset=<int>`, raw binary body (`application/octet-stream`) or multipart chunk -> `200 { upload_id, uploaded_bytes, total_size, progress }`
- `POST /api/projects/{project_id}/uploads/{upload_id}/complete` — finalizes file, verifies size/SHA-256, updates paired-file detection -> `200 { file: ProjectFile, pairing: PairingSummary }`
- `DELETE /api/projects/{project_id}/uploads/{upload_id}` — cancels/deletes upload
- `GET /api/projects/{project_id}/files` — lists uploaded files + detected samples & R1/R2 pair validation (`{ files, detected_input_type, samples, warnings }`)
- `DELETE /api/projects/{project_id}/files/{file_id}` — removes uploaded file & updates quota

### Interactive Results & Reports (`/api/projects/{project_id}/results`)
*(Accessible by owner, admin, anyone if `project.is_demo`, OR via `/api/share/{token}/results/...`)*
- `GET .../summary` — cohort overview: `{ project_name, reference: "GRCh38 (rCRS)", sample_count, total_variants, disease_associated_count, samples: [{ name, haplogroup, haplogroup_quality, total_variants, disease_variants, pass_variants, contamination_status, reports_available }] }`
- `GET .../samples/{sample}/variants` — query `?search=&gene=&filter_pass=&disease_only=&min_heteroplasmy=&max_heteroplasmy=&sort_by=&sort_dir=` -> `{ sample, genome_length: 16569, total_count, filtered_count, variants: VariantRecord[] }`
  - Each `VariantRecord` includes: `id`, `position`, `end`, `ref`, `alt`, `gene`, `gene_group` (`D-loop`|`rRNA`|`ND`|`CO`|`ATP`|`CYB`|`tRNA`), `molecule_type`, `annotation`, `aa_change`, `heteroplasmy`, `vcf_filter`, `mitomap_disease`, `mitomap_status`, `has_disease_record`, `clinvar_sig`, `clinvar_disease`, `gnomad_af_hom`, `gnomad_af_het`, `helix_af_hom`, `helix_af_het`, `dbsnp_id`, `pubmed_ids: string[]`, `predictors: { pathogenicity: Record<string, PredictorCall>, meta_predictors: Record<string, PredictorCall>, cancer_specific: Record<string, PredictorCall> }`
  - Each `PredictorCall`: `{ raw: string, label: string, severity: "pathogenic"|"likely_pathogenic"|"uncertain"|"benign"|"na", score?: string }`
- `GET .../haplogroups` — `{ total_samples, clusters: [{ label, count, percentage, populations: [{ id, label, frequency, color }] }], haplogroups: [{ label, count, percentage }], samples: [{ sample, haplogroup, quality, quality_pct, range, missing_mutations, global_private_mutations }] }`
- `GET .../tree` — `{ available: bool, reason?: string, newick?: string, sample_count: int, format: "newick" }`
- `GET .../reports` — lists available third-party HTML reports (MultiQC, Multi-Sample Qualimap, per-sample FastQC Forward/Reverse, Fastp, Qualimap) with URLs & unavailable reasons
- `GET .../reports/file/{relative_path:path}` — serves static HTML/CSS/JS/PNG assets from the job's `Results/` directory with strict path-traversal guard and safe CSP headers for iframe rendering
- `GET .../export/variants.csv?sample=<optional>` — CSV download
- `GET .../export/variants.xlsx?sample=<optional>` — Excel `.xlsx` download
- `GET .../export/bundle.zip` — full offline results ZIP archive (HTML reports, TSVs, VCFs, FASTA, Newick tree, logs)

### Native Sharing (`/api/projects/{project_id}/shares` & `/api/share/{token}`)
- `POST /api/projects/{project_id}/shares` — `{ expires_in_days?: int }` -> `201 { id, token, url, expires_at, created_at }`
- `GET /api/projects/{project_id}/shares` — list active/revoked links
- `DELETE /api/projects/{project_id}/shares/{share_id}` — revoke link
- `GET /api/share/{token}` — public metadata for shared read-only project
- `GET /api/share/{token}/results/...` — mirrors all read-only result & export endpoints

### PubMed Proxy (`/api/pubmed`)
- `GET /api/pubmed/{pmid}` — cached lookup via NCBI E-utilities esummary (`{ pmid, title, authors, journal, pubdate, url }`) with graceful offline fallback

### Admin (`/api/admin`) — requires `role == "admin"`
- `GET /api/admin/stats` — `{ total_users, active_jobs, queued_jobs, total_projects, total_storage_bytes, pipeline_mode }`
- `GET /api/admin/users` — list users with storage usage & project counts
- `PATCH /api/admin/users/{user_id}` — `{ role?, is_active?, quota_bytes?, max_concurrent_jobs? }`
- `GET /api/admin/jobs` — list all platform jobs/runs across users with cancel option
- `POST /api/admin/cleanup` — trigger expired-project retention cleanup immediately

---

## 4. Visual Design Contract ("Route Map")

- **Palette**:
  - Primary Brand Blue Rail: `#355BF1`
  - Deep Navy Ink / Active CTA: `#14245C`
  - Muted Navy Ink: `#3A4668` / `#5A668A`
  - Surface White: `#FFFFFF`
  - Soft Rail Tint / Table Header: `#EDF1FD`
  - Hairline Divider: `#DDE4F5`
  - Input Border: `#B9C3E0`
- **Gene Group Line Colors** (16,569 bp mitochondrial genome):
  - D-loop / tRNA: `#8A94AD`
  - rRNA (`MT-RNR1`, `MT-RNR2`): `#7A5AE0`
  - ND (`MT-ND1`..`MT-ND6`, `MT-ND4L`): `#355BF1`
  - CO (`MT-CO1`..`MT-CO3`): `#0B8A6A`
  - ATP (`MT-ATP6`, `MT-ATP8`): `#E38B00`
  - CYB (`MT-CYB`): `#D6336C`
- **Typography**: `Fira Sans` (400, 500, 700), self-hosted at `/fonts/FiraSans-*.ttf`, `font-variant-numeric: tabular-nums` on all numeric/genomic columns.
- **Accessibility (WCAG 2.2 AA)**:
  - Keyboard accessible controls, visible 2px focus rings, >=4.5:1 text contrast.
  - Predictor severity NEVER carried by color alone: always show explicit text label + semantic icon/shape badge (`Pathogenic`, `Likely pathogenic`, `Uncertain`, `Benign`, `N/A`).
  - Missing/unavailable results explicitly explained (never dead links or blank screens).

---

## 5. Slurm Workstation & NVIDIA Clara Parabricks Hybrid Contract

Added by user request to offload heavy analysis jobs to a remote GPU workstation running Slurm + NVIDIA Clara Parabricks.

### PipelineParameters Extensions (`app.pipeline.definitions.PipelineParameters`)
- `compute_backend: Literal["local", "slurm"] = "local"`
- `accelerator: Literal["cpu", "parabricks"] = "cpu"`
- `slurm_partition: str | None = None`
- `slurm_cpus: int = Field(default=8, ge=1, le=128)`
- `slurm_memory_gb: int = Field(default=32, ge=4, le=512)`
- `slurm_num_gpus: int = Field(default=1, ge=0, le=8)`
- `slurm_time_limit: str = Field(default="12:00:00")`

### Hybrid Parabricks Execution Strategy
- When `accelerator == "parabricks"` (on FASTQ input):
  - Replaces CPU `BWA-MEM + samtools + Picard AddOrReplaceReadGroups/Sort + index` with `pbrun fq2bam` on GPU (via `apptainer`, `docker`, or `native` runtime, image e.g. `nvcr.io/nvidia/clara/clara-parabricks:4.3.1-1`), outputting `Results/Sort_rCRS/<sample>.sort.bam` + `.bai` (preserving exact `Results/` compatibility).
  - Downstream `chrM` circular variant calling (`MitochondriaPipeline.wdl` with shifted `chrM` + GATK 4.6 `--mitochondria-mode`), `ANNOVAR/MitImpact`, `Qualimap 2`, `Haplogrep 3`, `HaploCheck`, and `IQ-TREE 2` run seamlessly on the sorted BAMs.
  - On BAM input, Parabricks `fq2bam` is automatically skipped (noted clearly in step plan).

### Slurm Backend (`app.pipeline.slurm_backend.SlurmBackend`)
- Connects via SSH (`sbatch --parsable`, `squeue`, `sacct`, `scancel`) using validated config (`SLURM_SSH_HOST`, `SLURM_SSH_PORT`, `SLURM_SSH_USER`, `SLURM_SSH_KEY_PATH`, `SLURM_PARTITION`, `SLURM_GPU_PARTITION`, `SLURM_ACCOUNT`, `SLURM_STORAGE_MODE=shared|rsync`, `SLURM_REMOTE_WORKDIR`).
- `shared` mode: maps local project dir to shared NFS/SMB path on workstation (zero file copy).
- `rsync` mode: syncs uploaded inputs to workstation before `sbatch` and syncs `Results/` + `Logs/` back upon completion.
- Emits structured `[MITOGEX_STEP] <step_key> <status> <message>` lines in the Slurm job script so the web orchestrator updates `PipelineStep` and streams live progress to SSE.

### Additional REST Endpoints
- `GET /api/compute/capabilities` -> `{ default_backend, backends: [{ id, label, available, reason? }], parabricks: { available, runtime, image, default_gpus, note }, slurm: { configured, default_partition, gpu_partition, storage_mode, max_cpus, max_memory_gb, max_gpus } }`
- `GET /api/admin/compute` (admin) -> full non-secret Slurm + Parabricks configuration & status
- `POST /api/admin/compute/test` (admin) -> tests SSH + `sinfo` + GPU/Parabricks availability -> `{ reachable, slurm_available, slurm_info, gpu_info, parabricks_available, message }`
- `PipelineRunDetail` includes `compute_backend`, `accelerator`, and `slurm_job_id` (nullable string).

