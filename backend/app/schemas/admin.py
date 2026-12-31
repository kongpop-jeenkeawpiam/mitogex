from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class AdminStatsResponse(BaseModel):
    total_users: int
    active_jobs: int
    queued_jobs: int
    total_projects: int
    total_storage_bytes: int
    pipeline_mode: str


class AdminUserItem(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    quota_bytes: int
    used_bytes: int
    max_concurrent_jobs: int
    project_count: int
    created_at: datetime


class AdminUsersResponse(BaseModel):
    items: list[AdminUserItem]


class AdminUserUpdateRequest(BaseModel):
    role: Literal["user", "admin"] | None = None
    is_active: bool | None = None
    quota_bytes: int | None = Field(default=None, ge=0)
    max_concurrent_jobs: int | None = Field(default=None, ge=1, le=32)


class AdminJobItem(BaseModel):
    run_id: str
    project_id: str
    project_name: str
    owner_email: str | None = None
    status: str
    mode: str
    compute_backend: str = "local"
    accelerator: str = "cpu"
    slurm_job_id: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    created_at: datetime
    error_message: str | None = None


class AdminJobsResponse(BaseModel):
    items: list[AdminJobItem]


class AdminCleanupResponse(BaseModel):
    deleted_projects: int
    reclaimed_bytes: int
    deleted_project_ids: list[str]


class ComputeBackendOption(BaseModel):
    id: Literal["local", "slurm"]
    label: str
    available: bool
    simulated: bool = False
    reason: str | None = None


class ParabricksCapabilities(BaseModel):
    available: bool
    simulated: bool = False
    runtime: str
    image: str
    default_gpus: int
    max_gpus: int
    note: str


class SlurmCapabilities(BaseModel):
    configured: bool
    simulated: bool = False
    default_partition: str
    gpu_partition: str
    storage_mode: str
    max_cpus: int
    max_memory_gb: int
    max_gpus: int
    default_time_limit: str


class ComputeCapabilitiesResponse(BaseModel):
    pipeline_mode: str
    default_backend: Literal["local", "slurm"]
    backends: list[ComputeBackendOption]
    parabricks: ParabricksCapabilities
    slurm: SlurmCapabilities


class AdminComputeResponse(BaseModel):
    pipeline_mode: str
    default_backend: str
    slurm_configured: bool
    slurm_ssh_host: str | None = None
    slurm_ssh_port: int
    slurm_ssh_user: str | None = None
    slurm_ssh_key_configured: bool
    slurm_partition: str
    slurm_gpu_partition: str
    slurm_account: str | None = None
    slurm_storage_mode: str
    slurm_remote_workdir: str
    slurm_remote_mitogex_root: str
    slurm_time_limit: str
    slurm_max_cpus: int
    slurm_max_memory_gb: int
    slurm_max_gpus: int
    parabricks_enabled: bool
    parabricks_runtime: str
    parabricks_image: str
    parabricks_num_gpus: int


class AdminComputeTestResponse(BaseModel):
    reachable: bool
    slurm_available: bool
    slurm_info: str | None = None
    gpu_info: str | None = None
    parabricks_available: bool
    message: str
