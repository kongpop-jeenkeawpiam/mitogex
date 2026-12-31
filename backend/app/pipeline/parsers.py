"""Parsers for MitoGEx bioinformatics pipeline outputs under Results/."""

from __future__ import annotations

import csv
import re
from collections import Counter
from pathlib import Path
from typing import Any

# Standard super-population metadata (Phylotree / 1000 Genomes conventions)
_POPULATION_META: dict[str, tuple[str, str]] = {
    "AFR": ("African", "#E38B00"),
    "AMR": ("Admixed American", "#D6336C"),
    "EAS": ("East Asian", "#0B8A6A"),
    "EUR": ("European", "#355BF1"),
    "SAS": ("South Asian", "#7A5AE0"),
    "OCE": ("Oceanian", "#0891B2"),
    "MDE": ("Middle Eastern", "#9333EA"),
}

# Built-in Phylotree macro-haplogroup population frequencies fallback (when tree.yaml is absent)
_BUILTIN_CLUSTER_FREQUENCIES: dict[str, dict[str, float]] = {
    "L0": {"AFR": 0.94, "AMR": 0.04, "MDE": 0.02},
    "L1": {"AFR": 0.91, "AMR": 0.07, "EUR": 0.02},
    "L2": {"AFR": 0.88, "AMR": 0.09, "EUR": 0.03},
    "L3": {"AFR": 0.82, "AMR": 0.11, "MDE": 0.05, "EUR": 0.02},
    "L4": {"AFR": 0.90, "MDE": 0.08, "EUR": 0.02},
    "L5": {"AFR": 0.96, "AMR": 0.04},
    "M": {"EAS": 0.48, "SAS": 0.41, "OCE": 0.06, "AMR": 0.05},
    "N": {"EUR": 0.25, "MDE": 0.30, "EAS": 0.25, "SAS": 0.20},
    "R": {"SAS": 0.45, "EUR": 0.25, "EAS": 0.20, "OCE": 0.10},
    "A": {"AMR": 0.62, "EAS": 0.35, "SAS": 0.03},
    "B": {"EAS": 0.46, "AMR": 0.38, "OCE": 0.16},
    "C": {"AMR": 0.56, "EAS": 0.40, "SAS": 0.04},
    "D": {"EAS": 0.68, "AMR": 0.24, "SAS": 0.08},
    "E": {"EAS": 0.72, "OCE": 0.28},
    "F": {"EAS": 0.86, "SAS": 0.10, "OCE": 0.04},
    "G": {"EAS": 0.82, "SAS": 0.15, "AMR": 0.03},
    "H": {"EUR": 0.76, "AMR": 0.12, "MDE": 0.08, "SAS": 0.04},
    "HV": {"MDE": 0.44, "EUR": 0.38, "SAS": 0.14, "AFR": 0.04},
    "I": {"EUR": 0.74, "MDE": 0.16, "SAS": 0.06, "AMR": 0.04},
    "J": {"EUR": 0.66, "MDE": 0.20, "AMR": 0.08, "SAS": 0.06},
    "K": {"EUR": 0.74, "MDE": 0.12, "AMR": 0.10, "SAS": 0.04},
    "O": {"OCE": 0.90, "EAS": 0.10},
    "P": {"OCE": 0.92, "EAS": 0.08},
    "Q": {"OCE": 0.94, "EAS": 0.06},
    "S": {"OCE": 0.95, "EAS": 0.05},
    "T": {"EUR": 0.68, "MDE": 0.18, "SAS": 0.08, "AMR": 0.06},
    "U": {"EUR": 0.58, "SAS": 0.20, "MDE": 0.12, "AMR": 0.06, "AFR": 0.04},
    "V": {"EUR": 0.84, "AMR": 0.10, "AFR": 0.06},
    "W": {"EUR": 0.56, "SAS": 0.26, "MDE": 0.14, "AMR": 0.04},
    "X": {"EUR": 0.52, "MDE": 0.24, "AMR": 0.18, "SAS": 0.06},
    "Y": {"EAS": 0.92, "AMR": 0.08},
    "Z": {"EAS": 0.84, "EUR": 0.10, "SAS": 0.06},
}

_PATHOGENICITY_PREDICTORS: list[tuple[str, str | None]] = [
    ("PolyPhen2", "PolyPhen2_score"),
    ("SIFT", "SIFT_score"),
    ("SIFT4G", "SIFT4G_score"),
    ("VEST", "VEST_pvalue"),
    ("Mitoclass1", None),
    ("SNPDryad", "SNPDryad_score"),
    ("MutationTaster", "MutationTaster_score"),
    ("FATHMM", "FATHMM_score"),
    ("AlphaMissense", "AlphaMissense_score"),
    ("PROVEAN", "PROVEAN_score"),
    ("MutationAssessor", "MutationAssessor_score"),
    ("MLC", "MLC_score"),
    ("PANTHER", "PANTHER_score"),
    ("PhD_SNP", "PhD_SNP_score"),
    ("APOGEE1", "APOGEE1_score"),
    ("APOGEE2", "APOGEE2_score"),
    ("CAROL", "CAROL_score"),
    ("MtoolBox", "MtoolBox_DS"),
    ("DEOGEN2", "DEOGEN2_score"),
]

_META_PREDICTORS: list[tuple[str, str | None]] = [
    ("CADD", "CADD_phred_score"),
    ("Condel", "Condel_score"),
    ("EFIN_SP", "EFIN_SP_score"),
    ("EFIN_HD", "EFIN_HD_score"),
    ("COVEC_WMV", "COVEC_WMV_score"),
    ("Meta_SNP", "Meta_SNP_score"),
]

_CANCER_PREDICTORS: list[tuple[str, str | None]] = [
    ("CHASM", "CHASM_pvalue"),
    ("SIFT_transf", "SIFT_transf_score"),
    ("PolyPhen2_transf", "PolyPhen2_transf_score"),
    ("MutationAssessor_transf", "MutationAssessor_transf_score"),
]

_PATHOGENIC_TOKENS = {
    "pathogenic",
    "damaging",
    "disease",
    "disease_causing",
    "disease causing",
    "disease_causing_automatic",
    "deleterious",
    "probably damaging",
    "probably_damaging",
    "probably-damaging",
    "high",
    "high impact",
    "high-impact",
    "high_impact",
    "driver",
    "d",
    "a",
}

_LIKELY_PATHOGENIC_TOKENS = {
    "likely pathogenic",
    "likely_pathogenic",
    "likely-pathogenic",
    "possibly damaging",
    "possibly_damaging",
    "possibly-damaging",
    "medium",
    "medium impact",
    "medium-impact",
    "medium_impact",
    "likely deleterious",
    "likely_deleterious",
}

_UNCERTAIN_TOKENS = {
    "vus",
    "vus-",
    "vus+",
    "uncertain",
    "uncertain significance",
    "uncertain_significance",
    "ambiguous",
    "low",
    "low impact",
    "low-impact",
    "low_impact",
}

_BENIGN_TOKENS = {
    "benign",
    "likely benign",
    "likely_benign",
    "likely-benign",
    "neutral",
    "tolerated",
    "polymorphism",
    "polymorphism_automatic",
    "passenger",
    "n",
    "t",
    "b",
}

_NA_TOKENS = {"", ".", "-", "na", "n/a", "none", "null", "unknown"}

_PMID_RE = re.compile(r"(?:PMID\s*[:#]?\s*|pubmed/)(\d{5,9})|\b(\d{6,9})\b", re.IGNORECASE)

# Approximate rCRS coordinate ranges for gene-group fallback
_RCRS_RANGES: list[tuple[int, int, str]] = [
    (1, 576, "D-loop"),
    (648, 3229, "rRNA"),
    (3307, 4262, "ND"),
    (4470, 5511, "ND"),
    (5904, 7445, "CO"),
    (7586, 8269, "CO"),
    (8366, 9207, "ATP"),
    (9207, 9990, "CO"),
    (10059, 10404, "ND"),
    (10470, 12137, "ND"),
    (12337, 14673, "ND"),
    (14747, 15887, "CYB"),
    (16024, 16569, "D-loop"),
]


def _clean_val(raw: Any) -> str:
    if raw is None:
        return ""
    val = str(raw).strip().strip('"').strip()
    if val in (".", "-", "N/A", "NA", "nan", "None"):
        return ""
    return val


def _parse_float(raw: Any) -> float | None:
    cleaned = _clean_val(raw)
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def map_gene_group(gene: str, position: int | None = None, molecule_type: str = "") -> str:
    """Map an mtDNA gene symbol (or rCRS coordinate) to one of the 7 Route-Map gene groups."""
    g = (gene or "").strip().upper()
    mol = (molecule_type or "").strip().lower()

    if g.startswith("MT-"):
        short = g[3:]
    else:
        short = g

    if short in {"DLOOP", "D-LOOP", "CR", "CONTROL_REGION", "CONTROL REGION", "HV1", "HV2", "HV3", "OH"} or "control" in mol or "d-loop" in g.lower():
        return "D-loop"
    if short in {"RNR1", "RNR2", "12S", "16S"} or "rrna" in mol:
        return "rRNA"
    if short.startswith("ND"):
        return "ND"
    if short.startswith("CO") or short.startswith("COX"):
        return "CO"
    if short.startswith("ATP"):
        return "ATP"
    if short in {"CYB", "CYTB"}:
        return "CYB"
    if (short.startswith("T") and len(short) in (2, 3) and short != "TR") or "trna" in mol or short.startswith("TRN"):
        return "tRNA"

    if position is not None:
        for start, end, group in _RCRS_RANGES:
            if start <= position <= end:
                return group
        return "tRNA"

    return "D-loop"


def classify_predictor(raw_value: Any, score_value: Any = None) -> dict[str, Any]:
    """Normalize a MitImpact predictor value into `{ raw, label, severity, score }`."""
    raw_str = "" if raw_value is None else str(raw_value).strip().strip('"')
    score_clean = _clean_val(score_value)
    normalized = raw_str.lower().strip()

    if normalized in _NA_TOKENS:
        return {
            "raw": raw_str or ".",
            "label": "N/A",
            "severity": "na",
            "score": score_clean or None,
        }

    if normalized in _PATHOGENIC_TOKENS:
        severity = "pathogenic"
    elif normalized in _LIKELY_PATHOGENIC_TOKENS:
        severity = "likely_pathogenic"
    elif normalized in _UNCERTAIN_TOKENS:
        severity = "uncertain"
    elif normalized in _BENIGN_TOKENS:
        severity = "benign"
    elif "pathogenic" in normalized or "damaging" in normalized or "deleterious" in normalized or "disease" in normalized:
        severity = "likely_pathogenic" if ("likely" in normalized or "possibly" in normalized) else "pathogenic"
    elif "benign" in normalized or "neutral" in normalized or "tolerated" in normalized or "polymorphism" in normalized:
        severity = "benign"
    elif "vus" in normalized or "uncertain" in normalized or "ambiguous" in normalized:
        severity = "uncertain"
    else:
        severity = "uncertain"

    label = raw_str.replace("_", " ").strip()
    label = label[0].upper() + label[1:] if label else "N/A"
    return {
        "raw": raw_str,
        "label": label,
        "severity": severity,
        "score": score_clean or None,
    }


def extract_pubmed_ids(*fields: str) -> list[str]:
    """Extract unique numeric PubMed IDs from curated reference strings."""
    found: list[str] = []
    seen: set[str] = set()
    for text in fields:
        cleaned = _clean_val(text)
        if not cleaned:
            continue
        for match in _PMID_RE.finditer(cleaned):
            pmid = match.group(1) or match.group(2)
            if pmid and pmid not in seen:
                seen.add(pmid)
                found.append(pmid)
    return found


def _build_aa_change(row: dict[str, str]) -> str:
    aa_ref = _clean_val(row.get("AA_ref"))
    aa_pos = _clean_val(row.get("AA_pos"))
    aa_alt = _clean_val(row.get("AA_alt"))
    if aa_ref and aa_pos and aa_alt:
        return f"p.{aa_ref}{aa_pos}{aa_alt}"
    hgvs = _clean_val(row.get("HGVS"))
    if hgvs:
        return hgvs
    return ""


def _parse_contamination_file(stats_dir: Path, sample_name: str) -> tuple[str, float | None]:
    path = stats_dir / f"{sample_name}.contamination_metrics.txt"
    if not path.is_file():
        return "N/A", None
    try:
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            reader = csv.DictReader(handle, delimiter="\t")
            for row in reader:
                normalized = {
                    (k or "").strip().strip('"').lower(): (v or "").strip().strip('"')
                    for k, v in row.items()
                }
                status = (
                    normalized.get("overall contamination status")
                    or normalized.get("contamination status")
                    or "N/A"
                )
                level = _parse_float(normalized.get("contamination level"))
                return status or "N/A", level
    except OSError:
        return "N/A", None
    return "N/A", None


def _discover_samples(results_dir: Path) -> list[str]:
    names: set[str] = set()

    annovar_dir = results_dir / "ANNOVAR"
    if annovar_dir.is_dir():
        for f in annovar_dir.glob("*.hg38_multianno_clean.txt"):
            names.add(f.name[: -len(".hg38_multianno_clean.txt")])
        for f in annovar_dir.glob("*.hg38_multianno.txt"):
            names.add(f.name[: -len(".hg38_multianno.txt")])

    haplo_dir = results_dir / "Haplogroup"
    if haplo_dir.is_dir():
        for f in haplo_dir.glob("*.txt"):
            if f.name.endswith(".qc.txt"):
                continue
            names.add(f.stem)

    for subdir_name in ("AlignmentQuality", "Fastp", "FastQC"):
        subdir = results_dir / subdir_name
        if subdir.is_dir():
            for child in subdir.iterdir():
                if child.is_dir():
                    base = re.sub(r"\.sort(\.realigned)?$", "", child.name)
                    if base:
                        names.add(base)

    stats_dir = results_dir / "Main_analysis_pipeline_output" / "Statistics"
    if stats_dir.is_dir():
        for f in stats_dir.glob("*.contamination_metrics.txt"):
            names.add(f.name[: -len(".contamination_metrics.txt")])

    return sorted(names)


def parse_sample_variants(results_dir: Path, sample_name: str) -> list[dict[str, Any]]:
    """Parse a sample's ANNOVAR + MitImpact 3.1.3 TSV file into structured VariantRecords."""
    results_dir = Path(results_dir)
    annovar_dir = results_dir / "ANNOVAR"
    candidates = [
        annovar_dir / f"{sample_name}.hg38_multianno_clean.txt",
        annovar_dir / f"{sample_name}.hg38_multianno.txt",
    ]
    tsv_path = next((p for p in candidates if p.is_file()), None)
    if tsv_path is None:
        return []

    variants: list[dict[str, Any]] = []
    with tsv_path.open("r", encoding="utf-8", errors="replace", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        for idx, raw_row in enumerate(reader, start=1):
            row = {(k or "").strip(): (v or "").strip() for k, v in raw_row.items()}
            pos_str = _clean_val(row.get("Start"))
            if not pos_str:
                continue
            try:
                position = int(float(pos_str))
            except ValueError:
                continue
            end_str = _clean_val(row.get("End"))
            try:
                end_pos = int(float(end_str)) if end_str else position
            except ValueError:
                end_pos = position

            ref = _clean_val(row.get("Ref")) or "."
            alt = _clean_val(row.get("Alt")) or "."
            gene = _clean_val(row.get("Gene_symbol")) or "MT-DLOOP"
            molecule_type = _clean_val(row.get("Molecule_type"))
            gene_group = map_gene_group(gene, position=position, molecule_type=molecule_type)
            annotation = (
                _clean_val(row.get("Extended_annotation"))
                or _clean_val(row.get("Functional_effect_detailed"))
                or _clean_val(row.get("Functional_effect_general"))
            )
            heteroplasmy = _parse_float(row.get("HeteroplasmyLevels"))
            vcf_filter = _clean_val(row.get("VCF_Filter")) or "PASS"

            mitomap_disease = _clean_val(row.get("MITOMAP_Disease_Clinical_info"))
            mitomap_status = _clean_val(row.get("MITOMAP_Disease_Status"))
            has_disease_record = bool(mitomap_disease) or bool(mitomap_status)

            clinvar_sig = _clean_val(row.get("Clinvar_CLNSIG"))
            clinvar_disease = _clean_val(row.get("Clinvar_CLNDN"))
            gnomad_af_hom = _clean_val(row.get("Gnomad_AF_hom"))
            gnomad_af_het = _clean_val(row.get("Gnomad_AF_het"))
            helix_af_hom = _clean_val(row.get("HelixMTdb_AF_hom"))
            helix_af_het = _clean_val(row.get("HelixMTdb_AF_het"))
            dbsnp_id = _clean_val(row.get("dbSNP_156"))

            pubmed_ids = extract_pubmed_ids(
                row.get("MITOMAP_General_GenBank_Curated_refs", ""),
                row.get("Clinvar_CLNDISDB", ""),
            )

            pathogenicity = {
                name: classify_predictor(row.get(name), row.get(score_col) if score_col else None)
                for name, score_col in _PATHOGENICITY_PREDICTORS
            }
            meta_predictors = {
                name: classify_predictor(row.get(name), row.get(score_col) if score_col else None)
                for name, score_col in _META_PREDICTORS
            }
            cancer_specific = {
                name: classify_predictor(row.get(name), row.get(score_col) if score_col else None)
                for name, score_col in _CANCER_PREDICTORS
            }

            variants.append(
                {
                    "id": f"{sample_name}:{position}:{ref}>{alt}:{idx}",
                    "position": position,
                    "end": end_pos,
                    "ref": ref,
                    "alt": alt,
                    "gene": gene,
                    "gene_group": gene_group,
                    "molecule_type": molecule_type or "Unknown",
                    "annotation": annotation,
                    "aa_change": _build_aa_change(row),
                    "heteroplasmy": heteroplasmy,
                    "vcf_filter": vcf_filter,
                    "mitomap_disease": mitomap_disease,
                    "mitomap_status": mitomap_status,
                    "has_disease_record": has_disease_record,
                    "clinvar_sig": clinvar_sig,
                    "clinvar_disease": clinvar_disease,
                    "gnomad_af_hom": gnomad_af_hom,
                    "gnomad_af_het": gnomad_af_het,
                    "helix_af_hom": helix_af_hom,
                    "helix_af_het": helix_af_het,
                    "dbsnp_id": dbsnp_id,
                    "pubmed_ids": pubmed_ids,
                    "predictors": {
                        "pathogenicity": pathogenicity,
                        "meta_predictors": meta_predictors,
                        "cancer_specific": cancer_specific,
                    },
                }
            )

    variants.sort(key=lambda item: (item["position"], item["ref"], item["alt"]))
    return variants


def _load_tree_yaml_frequencies(
    tree_yaml_path: Path | None,
) -> tuple[dict[str, dict[str, float]], dict[str, tuple[str, str]]]:
    """Load cluster population frequencies from Haplogrep3 tree.yaml if available, else built-in."""
    pop_meta = dict(_POPULATION_META)
    cluster_freqs: dict[str, dict[str, float]] = {
        k: dict(v) for k, v in _BUILTIN_CLUSTER_FREQUENCIES.items()
    }
    if tree_yaml_path is None or not Path(tree_yaml_path).is_file():
        return cluster_freqs, pop_meta

    try:
        import yaml  # type: ignore[import-untyped]
    except ImportError:
        return cluster_freqs, pop_meta

    try:
        data = yaml.safe_load(Path(tree_yaml_path).read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return cluster_freqs, pop_meta

    if not isinstance(data, dict):
        return cluster_freqs, pop_meta

    for pop in data.get("populations") or []:
        if isinstance(pop, dict) and pop.get("id"):
            pid = str(pop["id"])
            label = str(pop.get("label") or pop.get("name") or _POPULATION_META.get(pid, (pid, "#355BF1"))[0])
            color = str(pop.get("color") or _POPULATION_META.get(pid, (pid, "#355BF1"))[1])
            pop_meta[pid] = (label, color)

    for cluster in data.get("clusters") or []:
        if not isinstance(cluster, dict):
            continue
        label = str(cluster.get("label") or "").strip()
        freqs = cluster.get("frequencies")
        if label and isinstance(freqs, dict):
            parsed: dict[str, float] = {}
            for pop_id, val in freqs.items():
                try:
                    fval = float(val)
                except (TypeError, ValueError):
                    continue
                if fval > 0:
                    parsed[str(pop_id)] = fval
            if parsed:
                cluster_freqs[label] = parsed

    return cluster_freqs, pop_meta


def _haplogroup_to_cluster(haplogroup: str) -> str:
    hg = (haplogroup or "").strip()
    if not hg:
        return "Unknown"
    if re.match(r"^L[0-7]", hg):
        return hg[:2]
    if hg.startswith("HV"):
        return "HV"
    return hg[:1]


def parse_haplogroups(results_dir: Path, tree_yaml_path: Path | None = None) -> dict[str, Any]:
    """Parse Haplogrep 3 `.txt` and `.qc.txt` outputs into summary clusters and sample rows."""
    results_dir = Path(results_dir)
    haplo_dir = results_dir / "Haplogroup"
    cluster_freqs, pop_meta = _load_tree_yaml_frequencies(tree_yaml_path)

    samples_data: list[dict[str, Any]] = []
    if haplo_dir.is_dir():
        txt_files = sorted(
            f for f in haplo_dir.glob("*.txt") if not f.name.endswith(".qc.txt")
        )
        for txt_file in txt_files:
            sample_name = txt_file.stem
            haplogroup = ""
            quality = 0.0
            hg_range = ""
            missing_mutations = ""
            global_private_mutations = ""

            try:
                with txt_file.open("r", encoding="utf-8", errors="replace") as handle:
                    reader = csv.DictReader(handle, delimiter="\t")
                    first = next(reader, None)
                    if first:
                        norm = {(k or "").strip().strip('"').lower(): (v or "").strip().strip('"') for k, v in first.items()}
                        haplogroup = norm.get("haplogroup", "")
                        quality = _parse_float(norm.get("quality")) or 0.0
                        hg_range = norm.get("range", "")
                        missing_mutations = norm.get("not_found_polys", "")
                        global_private_mutations = norm.get("remaining_polys", "")
            except OSError:
                continue

            qc_file = haplo_dir / f"{sample_name}.qc.txt"
            if qc_file.is_file():
                try:
                    with qc_file.open("r", encoding="utf-8", errors="replace") as handle:
                        reader = csv.DictReader(handle, delimiter="\t")
                        qc_row = next(reader, None)
                        if qc_row:
                            # Haplogrep 3 names these columns with spaces: "Missing Mutations".
                            qnorm = {
                                (k or "").strip().strip('"').lower().replace(" ", "_"): (v or "").strip().strip('"')
                                for k, v in qc_row.items()
                            }
                            if qnorm.get("missing_mutations") is not None:
                                missing_mutations = qnorm.get("missing_mutations", missing_mutations)
                            if qnorm.get("global_private_mutations") is not None:
                                global_private_mutations = qnorm.get("global_private_mutations", global_private_mutations)
                            if not hg_range and qnorm.get("coverage"):
                                hg_range = qnorm.get("coverage", "")
                except OSError:
                    pass

            if not haplogroup:
                continue

            samples_data.append(
                {
                    "sample": sample_name,
                    "haplogroup": haplogroup,
                    "quality": round(quality, 4),
                    "quality_pct": round(quality * 100.0, 2),
                    "range": hg_range or "1-16569",
                    "missing_mutations": missing_mutations,
                    "global_private_mutations": global_private_mutations,
                }
            )

    total = len(samples_data)
    cluster_counts: Counter[str] = Counter()
    haplogroup_counts: Counter[str] = Counter()

    for item in samples_data:
        haplogroup_counts[item["haplogroup"]] += 1
        cluster_counts[_haplogroup_to_cluster(item["haplogroup"])] += 1

    clusters: list[dict[str, Any]] = []
    for label, count in sorted(cluster_counts.items(), key=lambda kv: (-kv[1], kv[0])):
        freq_map = cluster_freqs.get(label, {})
        populations = [
            {
                "id": pop_id,
                "label": pop_meta.get(pop_id, (pop_id, "#355BF1"))[0],
                "frequency": round(float(freq), 4),
                "color": pop_meta.get(pop_id, (pop_id, "#355BF1"))[1],
            }
            for pop_id, freq in sorted(freq_map.items(), key=lambda kv: -kv[1])
        ]
        clusters.append(
            {
                "label": label,
                "count": count,
                "percentage": round((count / total) * 100.0, 2) if total else 0.0,
                "populations": populations,
            }
        )

    haplogroups = [
        {
            "label": label,
            "count": count,
            "percentage": round((count / total) * 100.0, 2) if total else 0.0,
        }
        for label, count in sorted(haplogroup_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]

    return {
        "total_samples": total,
        "clusters": clusters,
        "haplogroups": haplogroups,
        "samples": samples_data,
    }


def parse_phylogenetic_tree(results_dir: Path) -> dict[str, Any]:
    """Read IQ-TREE 2 Newick consensus tree from Results/Phylogenetic/*.fasta.contree."""
    results_dir = Path(results_dir)
    phylo_dir = results_dir / "Phylogenetic"
    haplo_dir = results_dir / "Haplogroup"

    fasta_count = len(list(haplo_dir.glob("*.fasta"))) if haplo_dir.is_dir() else 0
    discovered_count = len(_discover_samples(results_dir))
    sample_count = max(fasta_count, discovered_count)

    contree_file: Path | None = None
    if phylo_dir.is_dir():
        for pattern in ("*.fasta.contree", "*.contree", "*.treefile", "*.nwk"):
            matches = sorted(phylo_dir.glob(pattern))
            if matches:
                contree_file = matches[0]
                break

    if contree_file is None:
        if sample_count < 3:
            reason = (
                f"Phylogenetic tree reconstruction with IQ-TREE 2 requires at least 3 samples "
                f"(this project currently has {sample_count})."
            )
        else:
            reason = "Phylogenetic tree output was not generated for this run."
        return {
            "available": False,
            "reason": reason,
            "newick": None,
            "sample_count": sample_count,
            "format": "newick",
        }

    newick = contree_file.read_text(encoding="utf-8", errors="replace").strip()
    if not newick:
        return {
            "available": False,
            "reason": "Phylogenetic tree file is empty.",
            "newick": None,
            "sample_count": sample_count,
            "format": "newick",
        }

    return {
        "available": True,
        "reason": None,
        "newick": newick,
        "sample_count": sample_count,
        "format": "newick",
    }


def _rel_posix(results_dir: Path, target: Path) -> str:
    return target.relative_to(results_dir).as_posix()


def _find_sample_reports(results_dir: Path, sample: str) -> dict[str, dict[str, Any]]:
    # Fastp
    fastp_path: Path | None = None
    fastp_dir = results_dir / "Fastp" / sample
    if fastp_dir.is_dir():
        direct = fastp_dir / f"{sample}.html"
        if direct.is_file():
            fastp_path = direct
        else:
            htmls = sorted(fastp_dir.glob("*.html"))
            fastp_path = htmls[0] if htmls else None

    # FastQC Forward & Reverse
    fastqc_fwd: Path | None = None
    fastqc_rev: Path | None = None
    fastqc_dir = results_dir / "FastQC" / sample
    if fastqc_dir.is_dir():
        htmls = sorted(fastqc_dir.glob("*.html"))
        for html_file in htmls:
            lname = html_file.name.lower()
            if fastqc_fwd is None and ("_1" in lname or "_r1" in lname or "forward" in lname):
                fastqc_fwd = html_file
            elif fastqc_rev is None and ("_2" in lname or "_r2" in lname or "reverse" in lname):
                fastqc_rev = html_file
        if fastqc_fwd is None and len(htmls) >= 1:
            fastqc_fwd = htmls[0]
        if fastqc_rev is None and len(htmls) >= 2:
            fastqc_rev = htmls[1]

    # Qualimap 2
    qualimap_path: Path | None = None
    aq_root = results_dir / "AlignmentQuality"
    if aq_root.is_dir():
        for folder_name in (sample, f"{sample}.sort", f"{sample}.sort.realigned"):
            candidate = aq_root / folder_name / "qualimapReport.html"
            if candidate.is_file():
                qualimap_path = candidate
                break

    return {
        "fastp": {
            "available": fastp_path is not None,
            "path": _rel_posix(results_dir, fastp_path) if fastp_path else None,
            "title": f"fastp Report ({sample})",
            "reason": None if fastp_path else "fastp report unavailable (skipped for BAM input or FastQC-only mode).",
        },
        "fastqc_forward": {
            "available": fastqc_fwd is not None,
            "path": _rel_posix(results_dir, fastqc_fwd) if fastqc_fwd else None,
            "title": f"FastQC Forward R1 ({sample})",
            "reason": None if fastqc_fwd else "FastQC Forward report unavailable (skipped for BAM input or fastp-only mode).",
        },
        "fastqc_reverse": {
            "available": fastqc_rev is not None,
            "path": _rel_posix(results_dir, fastqc_rev) if fastqc_rev else None,
            "title": f"FastQC Reverse R2 ({sample})",
            "reason": None if fastqc_rev else "FastQC Reverse report unavailable (skipped for BAM input or fastp-only mode).",
        },
        "qualimap": {
            "available": qualimap_path is not None,
            "path": _rel_posix(results_dir, qualimap_path) if qualimap_path else None,
            "title": f"Qualimap 2 BAM QC ({sample})",
            "reason": None if qualimap_path else "Qualimap 2 alignment report has not been generated for this sample.",
        },
    }


def list_third_party_reports(
    results_dir: Path,
    sample_name: str | None = None,
) -> dict[str, Any]:
    """Discover all available third-party HTML reports under Results/ with explicit reasons when absent."""
    results_dir = Path(results_dir)
    samples = _discover_samples(results_dir)

    multiqc_file = results_dir / "MultiQC" / "multiqc_report.html"
    multi_sample_file: Path | None = None
    ms_dir = results_dir / "MultiSample_QC"
    if ms_dir.is_dir():
        direct_ms = ms_dir / "multisampleBamQcReport.html"
        if direct_ms.is_file():
            multi_sample_file = direct_ms
        else:
            ms_htmls = sorted(ms_dir.glob("*.html"))
            multi_sample_file = ms_htmls[0] if ms_htmls else None

    ms_reason: str | None = None
    if multi_sample_file is None:
        if len(samples) < 2:
            ms_reason = (
                f"Multi-Sample BAM QC requires at least 2 samples "
                f"(found {len(samples)})."
            )
        else:
            ms_reason = "Multi-Sample BAM QC report has not been generated for this run."

    cohort_reports = {
        "multiqc": {
            "available": multiqc_file.is_file(),
            "path": _rel_posix(results_dir, multiqc_file) if multiqc_file.is_file() else None,
            "title": "MultiQC Cohort Report",
            "reason": None if multiqc_file.is_file() else "MultiQC report unavailable (read-level QC is skipped for BAM inputs).",
        },
        "multi_sample_qualimap": {
            "available": multi_sample_file is not None,
            "path": _rel_posix(results_dir, multi_sample_file) if multi_sample_file else None,
            "title": "Qualimap 2 Multi-Sample BAM QC",
            "reason": ms_reason,
        },
    }

    target_samples = [sample_name] if sample_name else samples
    per_sample = {s: _find_sample_reports(results_dir, s) for s in target_samples}

    return {
        "cohort": cohort_reports,
        "samples": per_sample,
        "selected_sample": sample_name,
    }


def _categorize_artifact(rel_path: str) -> str:
    top = rel_path.split("/", 1)[0]
    mapping = {
        "ANNOVAR": "variants",
        "Haplogroup": "haplogroups",
        "Phylogenetic": "phylogeny",
        "MultiQC": "qc",
        "Fastp": "qc",
        "FastQC": "qc",
        "AlignmentQuality": "alignment",
        "MultiSample_QC": "alignment",
        "Main_analysis_pipeline_output": "vcf",
        "Web": "reports",
    }
    if rel_path.startswith("Main_analysis_pipeline_output/Statistics"):
        return "statistics"
    return mapping.get(top, "other")


def list_downloadable_artifacts(results_dir: Path) -> list[dict[str, Any]]:
    """List all downloadable result files under Results/ with POSIX relative paths and byte sizes."""
    results_dir = Path(results_dir)
    if not results_dir.is_dir():
        return []

    artifacts: list[dict[str, Any]] = []
    for path in sorted(results_dir.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        rel = _rel_posix(results_dir, path)
        try:
            size = path.stat().st_size
        except OSError:
            size = 0
        artifacts.append(
            {
                "path": rel,
                "name": path.name,
                "category": _categorize_artifact(rel),
                "size_bytes": size,
            }
        )
    return artifacts


def parse_project_summary(results_dir: Path, project_name: str | None = None) -> dict[str, Any]:
    """Assemble cohort-level summary metrics and per-sample rollups from Results/."""
    results_dir = Path(results_dir)
    samples = _discover_samples(results_dir)
    haplo_summary = parse_haplogroups(results_dir)
    haplo_by_sample = {item["sample"]: item for item in haplo_summary["samples"]}
    reports = list_third_party_reports(results_dir)
    stats_dir = results_dir / "Main_analysis_pipeline_output" / "Statistics"

    total_variants = 0
    disease_associated_count = 0
    sample_summaries: list[dict[str, Any]] = []

    for sample in samples:
        variants = parse_sample_variants(results_dir, sample)
        sample_total = len(variants)
        sample_disease = sum(1 for v in variants if v["has_disease_record"])
        sample_pass = sum(1 for v in variants if (v["vcf_filter"] or "").upper() == "PASS")

        total_variants += sample_total
        disease_associated_count += sample_disease

        hg_info = haplo_by_sample.get(sample)
        contam_status, contam_level = _parse_contamination_file(stats_dir, sample)
        srep = reports["samples"].get(sample, {})

        sample_summaries.append(
            {
                "name": sample,
                "haplogroup": hg_info["haplogroup"] if hg_info else None,
                "haplogroup_quality": hg_info["quality"] if hg_info else None,
                "total_variants": sample_total,
                "disease_variants": sample_disease,
                "pass_variants": sample_pass,
                "contamination_status": contam_status,
                "contamination_level": contam_level,
                "reports_available": {
                    "multiqc": bool(reports["cohort"]["multiqc"]["available"]),
                    "fastp": bool(srep.get("fastp", {}).get("available")),
                    "fastqc_forward": bool(srep.get("fastqc_forward", {}).get("available")),
                    "fastqc_reverse": bool(srep.get("fastqc_reverse", {}).get("available")),
                    "qualimap": bool(srep.get("qualimap", {}).get("available")),
                    "multi_sample_qualimap": bool(
                        reports["cohort"]["multi_sample_qualimap"]["available"]
                    ),
                },
            }
        )

    inferred_name = project_name or (results_dir.parent.name if results_dir.parent else "MitoGEx Project")
    return {
        "project_name": inferred_name,
        "reference": "GRCh38 (rCRS)",
        "sample_count": len(sample_summaries),
        "total_variants": total_variants,
        "disease_associated_count": disease_associated_count,
        "samples": sample_summaries,
    }
