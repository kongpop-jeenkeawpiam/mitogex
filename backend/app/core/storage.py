from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Any, Iterable

from fastapi import HTTPException, status

from app.core.config import Settings

ALLOWED_EXTENSIONS: tuple[str, ...] = (
    ".fastq.gz",
    ".fq.gz",
    ".fastq",
    ".fq",
    ".bam",
    ".bai",
)

SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,240}$")
FASTQ_PAIR_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^(?P<sample>.+?)[._-]R(?P<read>[12])(?:_\d{3})?$", re.IGNORECASE),
    re.compile(r"^(?P<sample>.+?)[._-](?P<read>[12])$", re.IGNORECASE),
)


def validate_upload_filename(raw_filename: str) -> tuple[str, str]:
    """Validate and sanitize an uploaded genomic filename.

    Returns (safe_filename, file_type) where file_type is 'fastq', 'bam', or 'bai'.
    """
    if not raw_filename or "\x00" in raw_filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename.",
        )

    # Reject path separators or parent traversal
    if "/" in raw_filename or "\\" in raw_filename or ".." in raw_filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename must not contain directory paths or traversal sequences.",
        )

    filename = raw_filename.strip()
    if not SAFE_FILENAME_RE.match(filename):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Filename contains unsupported characters. Use letters, digits, "
                "dots, underscores, or hyphens."
            ),
        )

    lower = filename.lower()
    matched_ext = next((ext for ext in ALLOWED_EXTENSIONS if lower.endswith(ext)), None)
    if not matched_ext:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Unsupported file extension. Allowed extensions: "
                + ", ".join(ALLOWED_EXTENSIONS)
            ),
        )

    if matched_ext in (".fastq.gz", ".fq.gz", ".fastq", ".fq"):
        file_type = "fastq"
    elif matched_ext == ".bam":
        file_type = "bam"
    else:
        file_type = "bai"

    return filename, file_type


def infer_sample_and_pair(filename: str) -> tuple[str, str | None, str]:
    """Infer (sample_name, read_pair, file_type) from a validated filename."""
    safe_name, file_type = validate_upload_filename(filename)
    lower = safe_name.lower()

    if file_type == "fastq":
        stem = safe_name
        for ext in (".fastq.gz", ".fq.gz", ".fastq", ".fq"):
            if lower.endswith(ext):
                stem = safe_name[: -len(ext)]
                break
        for pattern in FASTQ_PAIR_PATTERNS:
            match = pattern.match(stem)
            if match:
                sample = match.group("sample").strip("._-") or stem
                read_pair = f"R{match.group('read')}"
                return sample, read_pair, "fastq"
        return stem, None, "fastq"

    if file_type == "bam":
        stem = safe_name[:-4]
        if stem.lower().endswith(".sort"):
            stem = stem[:-5]
        return stem or safe_name, None, "bam"

    # .bai
    stem = safe_name[:-4]
    if stem.lower().endswith(".bam"):
        stem = stem[:-4]
    if stem.lower().endswith(".sort"):
        stem = stem[:-5]
    return stem or safe_name, None, "bai"


def analyze_project_files(files: Iterable[Any]) -> dict[str, Any]:
    """Inspect ProjectFile records and summarize detected input type, samples, and warnings."""
    file_list = list(files)
    fastq_files = [f for f in file_list if f.file_type == "fastq"]
    bam_files = [f for f in file_list if f.file_type == "bam"]
    bai_files = [f for f in file_list if f.file_type == "bai"]

    warnings: list[str] = []
    if fastq_files and bam_files:
        detected_input_type = "mixed"
        warnings.append(
            "Both FASTQ and BAM files are present in this project. "
            "Remove one input type so every sample uses a consistent workflow."
        )
    elif fastq_files:
        detected_input_type = "fastq"
    elif bam_files:
        detected_input_type = "bam"
    elif bai_files:
        detected_input_type = "bam"
        warnings.append("Only .bai index files were uploaded without matching .bam alignment files.")
    else:
        detected_input_type = "none"

    sample_map: dict[str, dict[str, Any]] = {}
    for f in file_list:
        entry = sample_map.setdefault(
            f.sample_name,
            {
                "sample_name": f.sample_name,
                "input_type": "fastq" if f.file_type == "fastq" else "bam",
                "r1_file": None,
                "r2_file": None,
                "unpaired_files": [],
                "bam_file": None,
                "bai_file": None,
                "complete": False,
                "status_note": "",
            },
        )
        if f.file_type == "fastq":
            if f.read_pair == "R1":
                entry["r1_file"] = f.filename
            elif f.read_pair == "R2":
                entry["r2_file"] = f.filename
            else:
                entry["unpaired_files"].append(f.filename)
        elif f.file_type == "bam":
            entry["bam_file"] = f.filename
        elif f.file_type == "bai":
            entry["bai_file"] = f.filename

    samples: list[dict[str, Any]] = []
    for sample_name in sorted(sample_map.keys()):
        entry = sample_map[sample_name]
        if entry["r1_file"] or entry["r2_file"] or entry["unpaired_files"]:
            if entry["r1_file"] and entry["r2_file"]:
                entry["complete"] = True
                entry["status_note"] = "Paired-end R1/R2 ready"
            elif entry["r1_file"] and not entry["r2_file"]:
                entry["complete"] = False
                entry["status_note"] = "Missing R2 mate file"
                warnings.append(
                    f"Sample '{sample_name}' is missing its R2 paired-end FASTQ file."
                )
            elif entry["r2_file"] and not entry["r1_file"]:
                entry["complete"] = False
                entry["status_note"] = "Missing R1 mate file"
                warnings.append(
                    f"Sample '{sample_name}' is missing its R1 paired-end FASTQ file."
                )
            else:
                entry["complete"] = False
                entry["status_note"] = "Unrecognized R1/R2 pairing suffix"
                warnings.append(
                    f"Sample '{sample_name}' FASTQ file(s) lack _1/_2 or _R1/_R2 pairing suffixes."
                )
        elif entry["bam_file"]:
            entry["complete"] = True
            if entry["bai_file"]:
                entry["status_note"] = "BAM + BAI index ready"
            else:
                entry["status_note"] = "BAM ready (index will be generated during sorting)"
        else:
            entry["complete"] = False
            entry["status_note"] = "BAI index without matching BAM file"
            warnings.append(
                f"Sample '{sample_name}' has a .bai index file without a matching .bam file."
            )
        samples.append(entry)

    complete_count = sum(1 for s in samples if s["complete"])
    if complete_count == 1:
        warnings.append(
            "Single-sample cohort: Multi-Sample BAM QC requires >=2 samples and "
            "Phylogenetic Tree requires >=3 samples."
        )
    elif complete_count == 2:
        warnings.append(
            "Two-sample cohort: Phylogenetic Tree reconstruction requires >=3 samples "
            "and will be skipped automatically."
        )

    return {
        "detected_input_type": detected_input_type,
        "samples": samples,
        "warnings": warnings,
    }


def safe_join(base_dir: Path, *parts: str) -> Path:
    """Safely join path segments under base_dir, rejecting any traversal escape."""
    resolved_base = base_dir.resolve()
    candidate = resolved_base.joinpath(*parts).resolve()
    if not candidate.is_relative_to(resolved_base):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: invalid file path.",
        )
    return candidate


def get_project_storage_dirs(settings: Settings, project_id: str) -> dict[str, Path]:
    """Return and ensure standard storage directories for a project."""
    projects_root = settings.data_path / "projects"
    projects_root.mkdir(parents=True, exist_ok=True)
    project_dir = safe_join(projects_root, project_id)
    uploads_dir = project_dir / "uploads"
    chunks_dir = project_dir / "chunks"
    results_dir = project_dir / "Results"
    logs_dir = project_dir / "Logs"
    for directory in (project_dir, uploads_dir, chunks_dir, results_dir, logs_dir):
        directory.mkdir(parents=True, exist_ok=True)
    return {
        "project_dir": project_dir,
        "uploads_dir": uploads_dir,
        "chunks_dir": chunks_dir,
        "results_dir": results_dir,
        "logs_dir": logs_dir,
    }


def get_workspace_manager(settings: Settings):
    """Instantiate the shared pipeline WorkspaceManager."""
    from app.pipeline.workspace import WorkspaceManager

    return WorkspaceManager(
        data_root=settings.data_path,
        mitogex_root=settings.mitogex_root_path,
    )


def compute_directory_size(path: Path) -> int:
    if not path.exists():
        return 0
    total = 0
    for item in path.rglob("*"):
        if item.is_file() and not item.is_symlink():
            try:
                total += item.stat().st_size
            except OSError:
                pass
    return total


def remove_project_directory(settings: Settings, project_id: str) -> int:
    """Remove a project's on-disk workspace and return reclaimed bytes."""
    projects_root = settings.data_path / "projects"
    if not projects_root.exists():
        return 0
    project_dir = safe_join(projects_root, project_id)
    reclaimed = compute_directory_size(project_dir)
    if project_dir.exists():
        shutil.rmtree(project_dir, ignore_errors=True)
    return reclaimed
