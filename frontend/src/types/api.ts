export type UserRole = 'user' | 'admin';

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  quota_bytes: number;
  max_concurrent_jobs: number;
  created_at?: string;
}

export interface QuotaInfo {
  used_bytes: number;
  quota_bytes: number;
  active_jobs: number;
  max_concurrent_jobs: number;
  retention_days: number;
}

export interface AuthResponse {
  user: User;
  access_token: string;
}

export interface MeResponse {
  user: User;
  quota: QuotaInfo;
}

export type InputType = 'fastq' | 'bam' | 'auto';
export type PipelineMode = 'quick' | 'advanced';
export type QcTool = 'fastp' | 'fastqc';
export type ComputeBackend = 'local' | 'slurm';
export type AcceleratorMode = 'cpu' | 'parabricks';
export type StepStatus = 'pending' | 'running' | 'completed' | 'failed' | 'skipped' | 'cancelled';
export type ProjectStatus =
  | 'draft'
  | 'created'
  | 'ready'
  | 'queued'
  | 'running'
  | 'completed'
  | 'failed'
  | 'cancelled';

export interface PipelineParameters {
  mode: PipelineMode;
  qc_tool: QcTool;
  threads: number;
  enable_fastqc: boolean;
  fastqc_threads: number;
  enable_fastp: boolean;
  fastp_threads: number;
  fastp_quality_phred: number;
  fastp_unqualified_percent_limit: number;
  fastp_length_required: number;
  enable_bwa: boolean;
  bwa_threads: number;
  bwa_min_score: number;
  enable_sort_markdup: boolean;
  gatk_memory_gb: number;
  enable_qualimap: boolean;
  qualimap_threads: number;
  enable_mutect2: boolean;
  enable_mitimpact: boolean;
  enable_haplogrep: boolean;
  enable_phylogenetic: boolean;
  enable_haplocheck: boolean;
  compute_backend: ComputeBackend;
  accelerator: AcceleratorMode;
  slurm_partition?: string | null;
  slurm_cpus: number;
  slurm_memory_gb: number;
  slurm_num_gpus: number;
  slurm_time_limit: string;
}

export interface PipelineStep {
  id?: string;
  order: number;
  key: string;
  label: string;
  status: StepStatus;
  enabled?: boolean;
  skip_reason?: string | null;
  message?: string | null;
  started_at?: string | null;
  finished_at?: string | null;
  log_offset?: number;
}

export interface PipelineRunDetail {
  id: string;
  project_id: string;
  status: ProjectStatus;
  mode?: PipelineMode;
  compute_backend?: ComputeBackend;
  accelerator?: AcceleratorMode;
  slurm_job_id?: string | null;
  started_at?: string | null;
  finished_at?: string | null;
  error_message?: string | null;
  steps: PipelineStep[];
}

export interface ProjectSummary {
  id: string;
  name: string;
  description?: string | null;
  is_demo: boolean;
  input_type: InputType;
  mode?: PipelineMode;
  status: ProjectStatus;
  sample_count?: number;
  created_at?: string;
  updated_at?: string;
  expires_at?: string | null;
}

export interface ProjectDetail extends ProjectSummary {
  owner_id?: string | null;
  parameters?: Partial<PipelineParameters> | null;
  samples?: string[];
  latest_run?: PipelineRunDetail | null;
  steps?: PipelineStep[];
}

export interface ProjectListResponse {
  items: ProjectSummary[];
  demo_project_id?: string | null;
}

export interface UploadInitResponse {
  upload_id: string;
  chunk_size: number;
  uploaded_bytes: number;
  status: string;
}

export interface UploadChunkResponse {
  upload_id: string;
  uploaded_bytes: number;
  total_size: number;
  progress: number;
}

export interface ProjectFile {
  id: string;
  filename: string;
  file_type?: string;
  size_bytes: number;
  sample_name?: string | null;
  read_pair?: string | null;
  sha256?: string | null;
  created_at?: string;
}

export interface DetectedSamplePair {
  sample_name: string;
  input_type: string;
  r1_file?: string | null;
  r2_file?: string | null;
  unpaired_files?: string[];
  bam_file?: string | null;
  bai_file?: string | null;
  complete: boolean;
  status_note?: string | null;
}

export interface ProjectFilesResponse {
  files: ProjectFile[];
  detected_input_type: InputType;
  samples: DetectedSamplePair[];
  warnings: string[];
}

export interface UploadCompleteResponse {
  file: ProjectFile;
  pairing: {
    detected_input_type: InputType;
    samples: DetectedSamplePair[];
    warnings: string[];
  };
}

/* ==================== RESULTS ==================== */

export interface SampleOverview {
  name: string;
  haplogroup: string;
  haplogroup_quality?: number | null;
  total_variants: number;
  disease_variants: number;
  pass_variants: number;
  contamination_status?: string | null;
  reports_available?: Record<string, boolean>;
}

export interface CohortSummaryResponse {
  project_name: string;
  reference: string;
  sample_count: number;
  total_variants: number;
  disease_associated_count: number;
  samples: SampleOverview[];
}

export type GeneGroup = 'D-loop' | 'rRNA' | 'ND' | 'CO' | 'ATP' | 'CYB' | 'tRNA';
export type PredictorSeverity = 'pathogenic' | 'likely_pathogenic' | 'uncertain' | 'benign' | 'na';

export interface PredictorCall {
  raw: string;
  label: string;
  severity: PredictorSeverity;
  score?: string | null;
}

export interface VariantRecord {
  id: string;
  position: number;
  end: number;
  ref: string;
  alt: string;
  gene: string;
  gene_group: GeneGroup;
  molecule_type: string;
  annotation: string;
  aa_change: string;
  heteroplasmy: number | null;
  vcf_filter: string;
  mitomap_disease: string;
  mitomap_status: string;
  has_disease_record: boolean;
  clinvar_sig: string;
  clinvar_disease: string;
  gnomad_af_hom: string;
  gnomad_af_het: string;
  helix_af_hom: string;
  helix_af_het: string;
  dbsnp_id: string;
  pubmed_ids: string[];
  predictors: {
    pathogenicity: Record<string, PredictorCall>;
    meta_predictors: Record<string, PredictorCall>;
    cancer_specific: Record<string, PredictorCall>;
  };
}

export interface VariantsResponse {
  sample: string;
  genome_length: number;
  total_count: number;
  filtered_count: number;
  variants: VariantRecord[];
}

export interface ClusterPopulation {
  id: string;
  label: string;
  frequency: number;
  color: string;
}

export interface HaplogroupCluster {
  label: string;
  count: number;
  percentage: number;
  populations: ClusterPopulation[];
}

export interface HaplogroupCount {
  label: string;
  count: number;
  percentage: number;
}

export interface HaplogroupSampleRow {
  sample: string;
  haplogroup: string;
  quality: number | null;
  quality_pct: number | null;
  range: string;
  missing_mutations: string;
  global_private_mutations: string;
}

export interface HaplogroupsResponse {
  total_samples: number;
  clusters: HaplogroupCluster[];
  haplogroups: HaplogroupCount[];
  samples: HaplogroupSampleRow[];
}

export interface TreeResponse {
  available: boolean;
  reason?: string | null;
  newick?: string | null;
  sample_count: number;
  format: string;
}

export interface ReportEntry {
  available: boolean;
  url?: string | null;
  path?: string | null;
  relative_path?: string | null;
  title?: string | null;
  reason?: string | null;
}

export interface ReportsResponse {
  cohort?: {
    multiqc?: ReportEntry;
    multi_sample_qualimap?: ReportEntry;
  };
  multiqc?: ReportEntry;
  multi_sample_qualimap?: ReportEntry;
  samples?: Record<
    string,
    {
      fastp?: ReportEntry;
      fastqc_forward?: ReportEntry;
      fastqc_reverse?: ReportEntry;
      qualimap?: ReportEntry;
    }
  >;
  fastp?: ReportEntry;
  fastqc_forward?: ReportEntry;
  fastqc_reverse?: ReportEntry;
  qualimap?: ReportEntry;
}

/* ==================== SHARES & PUBMED ==================== */

export interface ShareLink {
  id: string;
  token: string;
  url: string;
  expires_at?: string | null;
  revoked_at?: string | null;
  created_at: string;
}

export interface PublicShareInfo {
  token: string;
  project: ProjectDetail;
  expires_at?: string | null;
  read_only?: boolean;
}

export interface PubMedArticle {
  pmid: string;
  title: string;
  authors: string[] | string;
  journal: string;
  pubdate: string;
  url: string;
  offline_fallback?: boolean;
}

/* ==================== LOGS ==================== */

export interface LogsResponse {
  offset: number;
  total_lines: number;
  lines: string[];
  status?: ProjectStatus;
}

/* ==================== ADMIN ==================== */

export interface AdminStats {
  total_users: number;
  active_jobs: number;
  queued_jobs: number;
  total_projects: number;
  total_storage_bytes: number;
  pipeline_mode: string;
}

export interface AdminUserRow extends User {
  used_bytes: number;
  project_count: number;
  active_jobs?: number;
}

export interface AdminJobRow {
  run_id: string;
  project_id: string;
  project_name: string;
  owner_email?: string | null;
  status: ProjectStatus;
  mode?: string;
  compute_backend?: ComputeBackend;
  accelerator?: AcceleratorMode;
  slurm_job_id?: string | null;
  started_at?: string | null;
  finished_at?: string | null;
  created_at?: string;
  error_message?: string | null;
  current_step?: string | null;
}

export interface CleanupResult {
  deleted_projects: number;
  reclaimed_bytes: number;
  message?: string;
}

/* ==================== COMPUTE & SLURM / PARABRICKS ==================== */

export interface ComputeBackendOption {
  id: ComputeBackend;
  label: string;
  available: boolean;
  simulated?: boolean;
  reason?: string | null;
}

export interface ComputeCapabilities {
  pipeline_mode: string;
  default_backend: ComputeBackend;
  backends: ComputeBackendOption[];
  parabricks: {
    available: boolean;
    simulated?: boolean;
    runtime: string;
    image: string;
    default_gpus: number;
    max_gpus: number;
    note: string;
  };
  slurm: {
    configured: boolean;
    simulated?: boolean;
    default_partition: string;
    gpu_partition: string;
    storage_mode: string;
    max_cpus: number;
    max_memory_gb: number;
    max_gpus: number;
    default_time_limit: string;
  };
}

export interface AdminComputeConfig {
  pipeline_mode: string;
  default_backend: string;
  slurm_configured: boolean;
  slurm_ssh_host?: string | null;
  slurm_ssh_port: number;
  slurm_ssh_user?: string | null;
  slurm_ssh_key_configured: boolean;
  slurm_partition: string;
  slurm_gpu_partition: string;
  slurm_account?: string | null;
  slurm_storage_mode: string;
  slurm_remote_workdir: string;
  slurm_remote_mitogex_root: string;
  slurm_time_limit: string;
  slurm_max_cpus: number;
  slurm_max_memory_gb: number;
  slurm_max_gpus: number;
  parabricks_enabled: boolean;
  parabricks_runtime: string;
  parabricks_image: string;
  parabricks_num_gpus: number;
}

export interface AdminComputeTestResult {
  reachable: boolean;
  slurm_available: boolean;
  slurm_info?: string | null;
  gpu_info?: string | null;
  parabricks_available: boolean;
  message: string;
}
