from __future__ import annotations

import mimetypes
from pathlib import Path
from typing import Any

from fastapi import HTTPException, status

from app.core.config import Settings
from app.core.storage import get_project_storage_dirs, get_workspace_manager, safe_join
from app.models.project import Project


def _get_results_dir(project: Project, settings: Settings) -> Path:
    try:
        wm = get_workspace_manager(settings)
        return wm.get_results_dir(project.id)
    except Exception:
        return get_project_storage_dirs(settings, project.id)["results_dir"]


def get_project_results_summary(project: Project, settings: Settings) -> dict[str, Any]:
    from app.pipeline.parsers import parse_project_summary

    results_dir = _get_results_dir(project, settings)
    summary = parse_project_summary(results_dir)
    # Normalize fields to guarantee exact contract keys
    samples = summary.get("samples", [])
    total_variants = summary.get(
        "total_variants",
        sum(int(s.get("total_variants", 0)) for s in samples),
    )
    disease_count = summary.get(
        "disease_associated_count",
        sum(int(s.get("disease_variants", 0)) for s in samples),
    )
    return {
        "project_name": project.name or summary.get("project_name", "MitoGEx Project"),
        "reference": summary.get("reference", "GRCh38 (rCRS)"),
        "sample_count": summary.get("sample_count", len(samples)),
        "total_variants": total_variants,
        "disease_associated_count": disease_count,
        "samples": samples,
    }


def _extract_sort_value(variant: dict[str, Any], sort_by: str) -> Any:
    if sort_by == "position":
        return int(variant.get("position", 0))
    if sort_by == "heteroplasmy":
        val = variant.get("heteroplasmy")
        return float(val) if val is not None else -1.0
    if sort_by == "gene":
        return str(variant.get("gene", "")).lower()
    if sort_by == "disease":
        return (1 if variant.get("has_disease_record") else 0, str(variant.get("mitomap_disease", "")))
    if sort_by == "filter":
        return str(variant.get("vcf_filter", "")).lower()
    return int(variant.get("position", 0))


def get_sample_variants(
    project: Project,
    sample: str,
    settings: Settings,
    *,
    search: str | None = None,
    gene: str | None = None,
    filter_pass: bool | None = None,
    disease_only: bool | None = None,
    min_heteroplasmy: float | None = None,
    max_heteroplasmy: float | None = None,
    sort_by: str = "position",
    sort_dir: str = "asc",
) -> dict[str, Any]:
    from app.pipeline.parsers import parse_sample_variants

    if "/" in sample or "\\" in sample or ".." in sample:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid sample name.",
        )

    results_dir = _get_results_dir(project, settings)
    all_variants = parse_sample_variants(results_dir, sample)
    total_count = len(all_variants)

    filtered = list(all_variants)
    if search:
        q = search.strip().lower()
        if q:
            filtered = [
                v
                for v in filtered
                if q in str(v.get("position", "")).lower()
                or q in str(v.get("gene", "")).lower()
                or q in str(v.get("gene_group", "")).lower()
                or q in str(v.get("mitomap_disease", "")).lower()
                or q in str(v.get("clinvar_disease", "")).lower()
                or q in str(v.get("aa_change", "")).lower()
                or q in str(v.get("annotation", "")).lower()
                or q in f"{v.get('ref', '')}>{v.get('alt', '')}".lower()
                or q in str(v.get("dbsnp_id", "")).lower()
            ]

    if gene:
        g = gene.strip().lower()
        if g and g != "all":
            filtered = [
                v
                for v in filtered
                if str(v.get("gene", "")).lower() == g
                or str(v.get("gene_group", "")).lower() == g
            ]

    if filter_pass is True:
        filtered = [
            v for v in filtered if str(v.get("vcf_filter", "")).strip().upper() == "PASS"
        ]

    if disease_only is True:
        filtered = [v for v in filtered if bool(v.get("has_disease_record"))]

    if min_heteroplasmy is not None:
        filtered = [
            v
            for v in filtered
            if v.get("heteroplasmy") is not None and float(v["heteroplasmy"]) >= min_heteroplasmy
        ]

    if max_heteroplasmy is not None:
        filtered = [
            v
            for v in filtered
            if v.get("heteroplasmy") is not None and float(v["heteroplasmy"]) <= max_heteroplasmy
        ]

    reverse = str(sort_dir).lower() == "desc"
    filtered.sort(key=lambda item: _extract_sort_value(item, sort_by), reverse=reverse)

    return {
        "sample": sample,
        "genome_length": 16569,
        "total_count": total_count,
        "filtered_count": len(filtered),
        "variants": filtered,
    }


def get_project_haplogroups(project: Project, settings: Settings) -> dict[str, Any]:
    from app.pipeline.parsers import parse_haplogroups

    results_dir = _get_results_dir(project, settings)
    candidate_yaml = settings.mitogex_root_path / "scripts" / "Web" / "online" / "tree.yaml"
    tree_yaml = candidate_yaml if candidate_yaml.exists() else None
    return parse_haplogroups(results_dir, tree_yaml_path=tree_yaml)


def get_project_tree(project: Project, settings: Settings) -> dict[str, Any]:
    from app.pipeline.parsers import parse_phylogenetic_tree

    results_dir = _get_results_dir(project, settings)
    return parse_phylogenetic_tree(results_dir)


def _attach_report_urls(node: Any, prefix: str) -> Any:
    """Recursively decorate relative report paths with full API file-serving URLs."""
    if isinstance(node, dict):
        updated = {k: _attach_report_urls(v, prefix) for k, v in node.items()}
        rel = updated.get("relative_path") or updated.get("path")
        if isinstance(rel, str) and rel and updated.get("available", True):
            clean_rel = rel.lstrip("/")
            updated["url"] = f"{prefix.rstrip('/')}/{clean_rel}"
        return updated
    if isinstance(node, list):
        return [_attach_report_urls(item, prefix) for item in node]
    return node


def get_project_reports(
    project: Project,
    file_url_prefix: str,
    settings: Settings,
    sample_name: str | None = None,
) -> dict[str, Any]:
    from app.pipeline.parsers import list_downloadable_artifacts, list_third_party_reports

    results_dir = _get_results_dir(project, settings)
    reports = list_third_party_reports(results_dir, sample_name=sample_name)
    artifacts = list_downloadable_artifacts(results_dir)

    decorated_reports = _attach_report_urls(reports, file_url_prefix)
    decorated_artifacts = _attach_report_urls(artifacts, file_url_prefix)

    if isinstance(decorated_reports, dict):
        return {
            **decorated_reports,
            "artifacts": decorated_artifacts,
        }
    return {
        "cohort": {},
        "samples": {},
        "artifacts": decorated_artifacts,
    }


def resolve_report_file(
    project: Project,
    relative_path: str,
    settings: Settings,
) -> tuple[Path, str]:
    """Safely resolve a static file inside the project's Results/ directory."""
    if not relative_path or "\x00" in relative_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid report path.",
        )

    try:
        wm = get_workspace_manager(settings)
        resolved = wm.safe_resolve_result_file(project.id, relative_path)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Path traversal is not permitted.",
        ) from exc
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Path traversal is not permitted.",
        ) from exc
    except HTTPException:
        raise
    except Exception:
        results_dir = _get_results_dir(project, settings)
        resolved = safe_join(results_dir, relative_path)

    if not resolved.exists() or not resolved.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Requested report file was not found.",
        )

    media_type, _ = mimetypes.guess_type(str(resolved))
    if not media_type:
        media_type = "application/octet-stream"
    return resolved, media_type
