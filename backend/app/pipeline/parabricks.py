"""NVIDIA Clara Parabricks command builders for GPU-accelerated mtDNA alignment/sorting."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

ParabricksRuntime = Literal["apptainer", "docker", "native"]

_SAFE_IMAGE_RE = re.compile(r"^[A-Za-z0-9._/:@-]+$")
_SAFE_RG_RE = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass(frozen=True)
class ParabricksConfig:
    """Immutable configuration for NVIDIA Clara Parabricks execution."""

    enabled: bool = False
    runtime: ParabricksRuntime = "apptainer"
    image: str = "nvcr.io/nvidia/clara/clara-parabricks:4.3.1-1"
    num_gpus: int = 1

    def validated_image(self) -> str:
        image = self.image.strip()
        if not image or not _SAFE_IMAGE_RE.match(image):
            raise ValueError(f"Invalid Parabricks container image reference: {self.image!r}")
        return image

    def validated_runtime(self) -> ParabricksRuntime:
        rt = self.runtime.strip().lower()
        if rt not in {"apptainer", "docker", "native"}:
            raise ValueError(
                f"Unsupported Parabricks runtime: {self.runtime!r} (expected apptainer, docker, or native)"
            )
        return rt  # type: ignore[return-value]


def sanitize_read_group(value: str, fallback: str = "MitoGEx") -> str:
    cleaned = _SAFE_RG_RE.sub("_", (value or "").strip()).strip("_")
    return cleaned or fallback


def build_fq2bam_command(
    config: ParabricksConfig,
    *,
    ref_fasta: Path | str,
    in_r1: Path | str,
    in_r2: Path | str,
    out_bam: Path | str,
    sample_name: str,
    project_name: str,
    mount_dirs: list[Path | str] | None = None,
    num_gpus: int | None = None,
) -> list[str]:
    """Build a safe argument-list command for `pbrun fq2bam` (NEVER uses shell=True).

    Produces a coordinate-sorted, read-group-tagged, indexed BAM matching MitoGEx's
    `Results/Sort_rCRS/<sample>.sort.bam` contract so Broad `MitochondriaPipeline.wdl`
    can run downstream chrM circular variant calling without changes.
    """
    runtime = config.validated_runtime()
    gpus = max(1, min(8, int(num_gpus if num_gpus is not None else config.num_gpus)))
    safe_sample = sanitize_read_group(sample_name, "sample")
    safe_project = sanitize_read_group(project_name, "MitoGEx")

    pbrun_args = [
        "pbrun",
        "fq2bam",
        "--ref",
        str(ref_fasta),
        "--in-fq",
        str(in_r1),
        str(in_r2),
        "--out-bam",
        str(out_bam),
        "--read-group-sm",
        safe_sample,
        "--read-group-lb",
        f"lib-{safe_sample}",
        "--read-group-pl",
        "illumina",
        "--read-group-id-prefix",
        safe_project,
        "--num-gpus",
        str(gpus),
    ]

    if runtime == "native":
        return pbrun_args

    image = config.validated_image()
    unique_mounts: list[str] = []
    for raw in mount_dirs or []:
        normalized = str(raw).strip()
        if normalized and normalized not in unique_mounts:
            unique_mounts.append(normalized)

    if runtime == "docker":
        cmd = ["docker", "run", "--rm", "--gpus", f"count={gpus}"]
        for m in unique_mounts:
            cmd.extend(["-v", f"{m}:{m}"])
        cmd.append(image)
        cmd.extend(pbrun_args)
        return cmd

    # Apptainer / Singularity
    image_ref = image if (image.endswith(".sif") or "://" in image) else f"docker://{image}"
    cmd = ["apptainer", "exec", "--nv"]
    if unique_mounts:
        cmd.extend(["-B", ",".join(f"{m}:{m}" for m in unique_mounts)])
    cmd.append(image_ref)
    cmd.extend(pbrun_args)
    return cmd
