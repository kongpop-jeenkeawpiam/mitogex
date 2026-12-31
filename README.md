# MitoGEx — Mitochondrial Genome Explorer

MitoGEx comes in two forms that run the same analysis scripts:

| | Runs on | Start with |
|---|---|---|
| **Desktop app** | Your own computer. Tools, input files and results stay there, and no MitoGEx server is needed. | [desktop/README.md](desktop/README.md) |
| **Web platform** | A server, for several users with accounts, uploads and share links. | The rest of this page |

## Web Platform

**MitoGEx** is a public multi-user web platform for end-to-end human mitochondrial DNA (mtDNA) sequencing analysis from paired-end FASTQ or BAM files (WGS & WES): quality control, alignment, variant calling, MitImpact 3.1.3 annotation, Haplogrep 3 haplogroup classification, phylogenetic reconstruction, and interactive reporting.

Published in *Genes* (MDPI, 17(3):338): [Link to Paper](https://www.mdpi.com/2073-4425/17/3/338)

---

## Architecture Overview

| Layer | Technology | Purpose |
|---|---|---|
| **Frontend** | React 18, Vite, TypeScript (`frontend/`) | Route-Map design system (`#355BF1`, self-hosted `Fira Sans`), interactive 16,569 bp mtDNA genome map, variants & 25+ pathogenicity predictors, haplogroup charts, interactive SVG phylogenetic tree, resumable chunked upload, live SSE run monitor, native share links, Admin console |
| **Backend API** | FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL/SQLite (`backend/`) | JWT + HttpOnly refresh cookie auth, guest Demo Cohort, multi-user storage quotas & retention cleanup, resumable chunked uploads with R1/R2 & BAM pairing, SSE log streaming, CSV/XLSX/ZIP exports, cached NCBI PubMed proxy, read-only share links (`/share/:token`) |
| **Pipeline Worker** | Python Orchestrator, Celery + Redis (`backend/app/pipeline/`, `scripts/`) | Per-project isolated workspaces preserving `Results/` contracts; supports **Local Worker**, **Slurm Workstation (SSH + Shared NFS / rsync)**, and user-selectable **CPU Standard** vs **NVIDIA Clara Parabricks Hybrid GPU (`pbrun fq2bam` + Broad `chrM` WDL)** |
| **Deployment** | Docker Compose (`docker/`, `docker-compose.yml`) | Web-first stack (`postgres`, `redis`, `api`, `worker`, `beat`, `frontend` Nginx reverse proxy) — no X11/Xvfb required |
| **Desktop app** | Java 17, Swing, JavaFX (`desktop/`) | Local app for one user, no server needed. Uses the same `scripts/` and the same `Results/` layout |

---

## Quick Start (Local Development — Zero External Dependencies)

By default, local development runs with SQLite (`./data/mitogex.db`), in-process background tasks, and `MITOGEX_PIPELINE_MODE=mock` (pre-seeding a 6-sample **Demo Cohort** so every report, chart, tree, and CPU/GPU workflow can be explored immediately).

### 1. Backend API
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
- API docs: `http://localhost:8000/api/docs`
- Default bootstrap admin: `admin@mitogex.local` / `AdminMitoGEx2026!` (override via `MITOGEX_ADMIN_EMAIL` & `MITOGEX_ADMIN_PASSWORD`)

### 2. Frontend Web UI
```bash
cd frontend
npm install
npm run dev
```
- Open `http://localhost:5173` (Vite proxies `/api` to `http://localhost:8000`).
- Or build `frontend/dist` (`npm run build`) and serve both UI & API from FastAPI directly on `http://localhost:8000`.

---

## Production Deployment (Docker Compose)

1. Copy `.env.example` to `.env` and set a strong random `JWT_SECRET_KEY`, `POSTGRES_PASSWORD`, and admin credentials:
   ```bash
   cp .env.example .env
   ```
2. Start the full stack (`postgres`, `redis`, `api`, `worker`, `beat`, `frontend`):
   ```bash
   docker compose up -d --build
   ```
3. Open `http://localhost:8080`.

### Enabling Real Bioinformatics Execution (`MITOGEX_PIPELINE_MODE=real`)

Due to third-party licensing restrictions, **ANNOVAR**, **MitImpact 3.1.3**, and **GRCh38/chrM references** are not redistributed:
1. Obtain `annovar.latest.tar.gz` from [OpenBioinformatics](https://www.openbioinformatics.org/annovar/annovar_download_form.php) and extract into `Software/annovar/`.
2. Download MitImpact 3.1.3 from [MitImpact](https://mitimpact.mcb2lab.org/) and format it:
   ```bash
   bash mitimpact_format.sh mitimpact_original.txt > Software/annovar/humandb/hg38_MitImpact313.txt
   ```
3. Mount `Software/` (including `References/`, `gatk/`, `picard/`, `haplogrep3/`, `mtdnaserver/`, `annovar/`, `cromwell-87.jar`) into the `worker` container and set `MITOGEX_PIPELINE_MODE=real`.

---

## Slurm Workstation & NVIDIA Clara Parabricks (Hybrid GPU)

Users can select **CPU Standard** or **GPU Accelerated (NVIDIA Parabricks)** directly in both **Quick Mode** and **Advanced Mode**:

- **Hybrid GPU+CPU strategy**: On FASTQ inputs, NVIDIA Clara Parabricks `pbrun fq2bam` accelerates GRCh38 alignment, coordinate sorting, read-group tagging, and BAM indexing on GPU (`~10–30×` faster on WGS/WES) and writes directly to `Results/Sort_rCRS/<sample>.sort.bam`. Broad's `MitochondriaPipeline.wdl` (`GATK 4.6 --mitochondria-mode` on canonical + 8 kb shifted `chrM`) then runs circular mtDNA variant calling, followed by ANNOVAR/MitImpact, Qualimap 2, Haplogrep 3, IQ-TREE 2, and HaploCheck.
- **Slurm Offloading**: Configure `.env` with `SLURM_SSH_HOST`, `SLURM_SSH_USER`, `SLURM_SSH_KEY_PATH`, `SLURM_PARTITION`, `SLURM_GPU_PARTITION`, `SLURM_STORAGE_MODE=shared|rsync`, `PARABRICKS_ENABLED=true`, and `PARABRICKS_RUNTIME=apptainer|docker|native`.
- Use **Admin Console → Test Workstation Connection** (`POST /api/admin/compute/test`) to verify SSH reachability, Slurm partitions (`sinfo`), GPUs (`nvidia-smi`), and container runtime availability.

---

## Testing

```bash
# Backend unit, pipeline, Slurm/Parabricks, and full API integration tests
cd backend && pytest -q

# Frontend TypeScript check, Vitest unit tests, and production bundle
cd frontend && npx tsc --noEmit && npm test && npm run build

# Desktop app and HTML report pages
cd desktop && mvn test
```

A change in `scripts/` affects both forms, so run all three.

---

## Documentation
- Architecture & REST API Contract: [docs/web-architecture-contract.md](docs/web-architecture-contract.md)
- Route-Map Design System: [DESIGN.md](DESIGN.md)
- Product Context & Principles: [PRODUCT.md](PRODUCT.md)

## Funding & Citation
Supported by the **Graduate Scholarship from the Faculty of Medicine, Prince of Songkla University**.
> *Jeenkeawpiam K, Srifa P, Nokchan N, Khongcharoen N, Binkasem A, Sangkhathat S. MitoGEx: An Integrated Platform for Streamlined Human Mitochondrial Genome Analysis. Genes. 2026; 17(3):338.*
