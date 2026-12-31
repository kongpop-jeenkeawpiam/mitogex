from __future__ import annotations

import csv
import io
import re
import zipfile
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from app.core.config import Settings
from app.core.storage import get_project_storage_dirs
from app.models.project import Project
from app.services.results_service import get_project_results_summary, get_sample_variants

EXPORT_COLUMNS: tuple[tuple[str, str], ...] = (
    ("sample", "Sample"),
    ("position", "Position"),
    ("end", "End"),
    ("ref", "Ref"),
    ("alt", "Alt"),
    ("gene", "Gene"),
    ("gene_group", "Gene Group"),
    ("molecule_type", "Molecule Type"),
    ("annotation", "Annotation"),
    ("aa_change", "AA Change"),
    ("heteroplasmy", "Heteroplasmy"),
    ("vcf_filter", "VCF Filter"),
    ("mitomap_disease", "MITOMAP Disease"),
    ("mitomap_status", "MITOMAP Status"),
    ("clinvar_sig", "ClinVar Significance"),
    ("clinvar_disease", "ClinVar Disease"),
    ("gnomad_af_hom", "gnomAD AF Hom"),
    ("gnomad_af_het", "gnomAD AF Het"),
    ("helix_af_hom", "HelixMTdb AF Hom"),
    ("helix_af_het", "HelixMTdb AF Het"),
    ("dbsnp_id", "dbSNP"),
    ("pubmed_ids", "PubMed IDs"),
)


def _slugify(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("_")
    return slug or "mitogex"


def _collect_variants(
    project: Project,
    sample: str | None,
    settings: Settings,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if sample:
        sample_names = [sample]
    else:
        summary = get_project_results_summary(project, settings)
        sample_names = [s["name"] for s in summary.get("samples", []) if s.get("name")]

    for sample_name in sample_names:
        data = get_sample_variants(project, sample_name, settings)
        for variant in data.get("variants", []):
            row = {**variant, "sample": sample_name}
            pmids = row.get("pubmed_ids", [])
            row["pubmed_ids"] = "; ".join(pmids) if isinstance(pmids, list) else str(pmids or "")
            rows.append(row)
    return rows


def export_variants_csv(
    project: Project,
    sample: str | None,
    settings: Settings,
) -> tuple[bytes, str]:
    rows = _collect_variants(project, sample, settings)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([header for _, header in EXPORT_COLUMNS])
    for row in rows:
        writer.writerow([row.get(key, "") for key, _ in EXPORT_COLUMNS])

    suffix = f"_{_slugify(sample)}" if sample else "_cohort"
    filename = f"{_slugify(project.name)}{suffix}_variants.csv"
    return buffer.getvalue().encode("utf-8"), filename


def export_variants_xlsx(
    project: Project,
    sample: str | None,
    settings: Settings,
) -> tuple[bytes, str]:
    summary = get_project_results_summary(project, settings)
    rows = _collect_variants(project, sample, settings)

    workbook = Workbook()
    header_fill = PatternFill(start_color="EDF1FD", end_color="EDF1FD", fill_type="solid")
    header_font = Font(bold=True, color="14245C")

    # Sheet 1: Variants
    ws_variants = workbook.active
    ws_variants.title = "Variants"
    ws_variants.append([header for _, header in EXPORT_COLUMNS])
    for cell in ws_variants[1]:
        cell.fill = header_fill
        cell.font = header_font

    for row in rows:
        ws_variants.append([row.get(key, "") for key, _ in EXPORT_COLUMNS])
    ws_variants.freeze_panes = "A2"

    for col_cells in ws_variants.columns:
        max_len = max((len(str(c.value or "")) for c in col_cells), default=10)
        ws_variants.column_dimensions[col_cells[0].column_letter].width = min(max_len + 3, 42)

    # Sheet 2: Cohort Summary
    ws_summary = workbook.create_sheet(title="Cohort Summary")
    summary_headers = [
        "Sample",
        "Haplogroup",
        "Haplogroup Quality",
        "Total Variants",
        "Disease Variants",
        "PASS Variants",
        "Contamination",
    ]
    ws_summary.append(summary_headers)
    for cell in ws_summary[1]:
        cell.fill = header_fill
        cell.font = header_font

    for s in summary.get("samples", []):
        if sample and s.get("name") != sample:
            continue
        ws_summary.append(
            [
                s.get("name", ""),
                s.get("haplogroup", "N/A"),
                s.get("haplogroup_quality", ""),
                s.get("total_variants", 0),
                s.get("disease_variants", 0),
                s.get("pass_variants", 0),
                s.get("contamination_status", "Not assessed"),
            ]
        )
    ws_summary.freeze_panes = "A2"

    output = io.BytesIO()
    workbook.save(output)

    suffix = f"_{_slugify(sample)}" if sample else "_cohort"
    filename = f"{_slugify(project.name)}{suffix}_variants.xlsx"
    return output.getvalue(), filename


def export_project_bundle_zip(
    project: Project,
    settings: Settings,
) -> tuple[bytes, str]:
    dirs = get_project_storage_dirs(settings, project.id)
    project_root = dirs["project_dir"].resolve()
    include_roots = [
        ("Results", dirs["results_dir"]),
        ("Logs", dirs["logs_dir"]),
    ]

    output = io.BytesIO()
    with zipfile.ZipFile(output, mode="w", compression=zipfile.ZIP_DEFLATED) as archive:
        for arc_prefix, base_dir in include_roots:
            if not base_dir.exists():
                continue
            resolved_base = base_dir.resolve()
            for file_path in sorted(resolved_base.rglob("*")):
                if not file_path.is_file() or file_path.is_symlink():
                    continue
                resolved_file = file_path.resolve()
                if not resolved_file.is_relative_to(project_root):
                    continue
                rel_path = resolved_file.relative_to(resolved_base).as_posix()
                archive.write(resolved_file, arcname=f"{arc_prefix}/{rel_path}")

    filename = f"{_slugify(project.name)}_results_bundle.zip"
    return output.getvalue(), filename
