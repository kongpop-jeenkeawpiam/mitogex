# MitoGEx Web Platform — Docker Deployment Guide

MitoGEx runs as a web-first, multi-container Docker Compose stack with **no X11, Xvfb, or desktop forwarding required**.

## Services

| Service | Image / Dockerfile | Purpose |
|---|---|---|
| `frontend` | `docker/Dockerfile.frontend` (Nginx + built React SPA) | Serves the Route-Map web UI on port `${WEB_PORT:-8080}`, proxies `/api/` and SSE streams to `api` |
| `api` | `docker/Dockerfile.api` (FastAPI + Uvicorn) | Auth, resumable chunked uploads, project/results/export/share/admin APIs, SSE log streaming |
| `worker` | `docker/Dockerfile.worker` (Celery worker) | Executes isolated per-project mitochondrial analysis jobs (`mock` or `real` mode) |
| `beat` | `docker/Dockerfile.worker` (Celery beat) | Runs scheduled expired-project retention cleanup |
| `postgres` | `postgres:16-alpine` | Persistent multi-user database (users, projects, runs, steps, shares) |
| `redis` | `redis:7-alpine` | Celery task broker, result backend, and auth rate-limiting store |

---

## Quick Start

1. Create your environment file from the template:
   ```bash
   cp .env.example .env
   ```
2. Update `.env` before exposing publicly:
   - `JWT_SECRET_KEY` — set a 64+ character random secret.
   - `POSTGRES_PASSWORD` — set a strong database password and update `DATABASE_URL` to match.
   - `MITOGEX_ADMIN_EMAIL` and `MITOGEX_ADMIN_PASSWORD` — bootstrap administrator credentials.
   - `CORS_ORIGINS` — set your public web origin (e.g. `https://mitogex.example.org`).
   - `COOKIE_SECURE=true` — enable when serving behind HTTPS/TLS.
3. Build and launch:
   ```bash
   docker compose up -d --build
   ```
4. Verify health:
   ```bash
   docker compose ps
   curl -fsS http://localhost:8080/api/health
   ```

---

## Enabling Real Bioinformatics Pipelines (`MITOGEX_PIPELINE_MODE=real`)

By default, `.env.example` starts with `MITOGEX_PIPELINE_MODE=mock` so the full multi-user web platform can be verified immediately without licensed third-party databases.

To run real FASTQ/BAM analyses in production:

1. Prepare `./Software/` on the host containing:
   - `Software/References/hg38/` and `Software/References/chrM/`
   - `Software/gatk/`, `Software/picard/picard.jar`, `Software/cromwell-87.jar`
   - `Software/haplogrep3/` (with `trees/`), `Software/mtdnaserver/haplocheckCLI.jar`
   - `Software/annovar/` and formatted `Software/annovar/humandb/hg38_MitImpact313.txt`
   - Conda/bioinformatics binaries (`fastqc`, `fastp`, `multiqc`, `bwa`, `samtools`, `qualimap`, `iqtree2`) installed in the worker image or mounted on `PATH`.
2. Uncomment the read-only `./Software` volume mount under the `worker` service in `docker-compose.yml`:
   ```yaml
   volumes:
     - mitogex_data:/data/mitogex
     - ./Software:/opt/mitogex/Software:ro
   ```
3. Set `MITOGEX_PIPELINE_MODE=real` in `.env` and restart:
   ```bash
   docker compose up -d --force-recreate api worker
   ```

---

## Volumes & Data Lifecycle

- `pg_data`: PostgreSQL data files
- `redis_data`: Redis AOF persistence
- `mitogex_data`: Per-project isolated workspaces (`/data/mitogex/projects/<project_id>/{uploads,Results,Logs}`)
- Retention cleanup runs automatically via Celery Beat (controlled by `MITOGEX_RETENTION_DAYS`, default `30`) and can also be triggered on demand from `/admin`.

---

## Offloading Analysis Jobs to a Slurm + NVIDIA Parabricks Workstation

To submit heavy WGS/WES analyses to a GPU workstation managed by Slurm:

1. Mount an SSH private key into `api` and `worker` (read-only) and configure `.env`:
   ```env
   MITOGEX_PIPELINE_MODE=real
   MITOGEX_EXECUTION_BACKEND=slurm
   SLURM_SSH_HOST=workstation.lab.local
   SLURM_SSH_USER=mitogex
   SLURM_SSH_KEY_PATH=/run/secrets/slurm_ssh_key
   SLURM_PARTITION=cpu
   SLURM_GPU_PARTITION=gpu
   SLURM_STORAGE_MODE=shared   # or rsync
   SLURM_REMOTE_WORKDIR=/data/mitogex
   SLURM_REMOTE_MITOGEX_ROOT=/opt/mitogex
   PARABRICKS_ENABLED=true
   PARABRICKS_RUNTIME=apptainer # apptainer | docker | native
   PARABRICKS_IMAGE=nvcr.io/nvidia/clara/clara-parabricks:4.3.1-1
   PARABRICKS_NUM_GPUS=1
   ```
2. Open **Admin Console → Slurm Workstation & NVIDIA Parabricks GPU → Test workstation connection** to verify SSH reachability, `sinfo`, `nvidia-smi`, and container runtime status.
3. Users can then choose **CPU Standard** or **GPU Accelerated (NVIDIA Parabricks)** per analysis in both Quick Mode and Advanced Mode.
