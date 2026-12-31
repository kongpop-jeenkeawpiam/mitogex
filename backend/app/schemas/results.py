from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class PredictorCall(BaseModel):
    raw: str = ""
    label: str = "N/A"
    severity: str = "na"
    score: str | None = None


class VariantPredictors(BaseModel):
    pathogenicity: dict[str, PredictorCall] = Field(default_factory=dict)
    meta_predictors: dict[str, PredictorCall] = Field(default_factory=dict)
    cancer_specific: dict[str, PredictorCall] = Field(default_factory=dict)


class VariantRecord(BaseModel):
    id: str
    position: int
    end: int
    ref: str
    alt: str
    gene: str
    gene_group: str
    molecule_type: str = ""
    annotation: str = ""
    aa_change: str = ""
    heteroplasmy: float | None = None
    vcf_filter: str = ""
    mitomap_disease: str = ""
    mitomap_status: str = ""
    has_disease_record: bool = False
    clinvar_sig: str = ""
    clinvar_disease: str = ""
    gnomad_af_hom: str = ""
    gnomad_af_het: str = ""
    helix_af_hom: str = ""
    helix_af_het: str = ""
    dbsnp_id: str = ""
    pubmed_ids: list[str] = Field(default_factory=list)
    predictors: VariantPredictors = Field(default_factory=VariantPredictors)


class SampleSummaryItem(BaseModel):
    name: str
    haplogroup: str | None = None
    haplogroup_quality: float | None = None
    total_variants: int = 0
    disease_variants: int = 0
    pass_variants: int = 0
    contamination_status: str = "Not assessed"
    reports_available: dict[str, bool] = Field(default_factory=dict)


class ProjectResultsSummaryResponse(BaseModel):
    project_name: str
    reference: str = "GRCh38 (rCRS)"
    sample_count: int
    total_variants: int
    disease_associated_count: int
    samples: list[SampleSummaryItem] = Field(default_factory=list)


class SampleVariantsResponse(BaseModel):
    sample: str
    genome_length: int = 16569
    total_count: int
    filtered_count: int
    variants: list[VariantRecord] = Field(default_factory=list)


class HaplogroupPopulation(BaseModel):
    id: str
    label: str
    frequency: float
    color: str


class HaplogroupCluster(BaseModel):
    label: str
    count: int
    percentage: float
    populations: list[HaplogroupPopulation] = Field(default_factory=list)


class HaplogroupCount(BaseModel):
    label: str
    count: int
    percentage: float


class HaplogroupSampleRow(BaseModel):
    sample: str
    haplogroup: str
    quality: float | None = None
    quality_pct: float | None = None
    range: str = ""
    missing_mutations: str = ""
    global_private_mutations: str = ""


class HaplogroupsResponse(BaseModel):
    total_samples: int
    clusters: list[HaplogroupCluster] = Field(default_factory=list)
    haplogroups: list[HaplogroupCount] = Field(default_factory=list)
    samples: list[HaplogroupSampleRow] = Field(default_factory=list)


class PhylogeneticTreeResponse(BaseModel):
    available: bool
    reason: str | None = None
    newick: str | None = None
    sample_count: int = 0
    format: str = "newick"


class ReportsListResponse(BaseModel):
    cohort: dict[str, Any] = Field(default_factory=dict)
    samples: dict[str, Any] = Field(default_factory=dict)
    artifacts: list[dict[str, Any]] = Field(default_factory=list)


class PubMedArticleResponse(BaseModel):
    pmid: str
    title: str
    authors: list[str] = Field(default_factory=list)
    journal: str = ""
    pubdate: str = ""
    url: str
    source: str = "ncbi"
