from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProjectCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str = Field(default="", max_length=2000)
    input_type: Literal["fastq", "bam", "auto"] = "auto"

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Project name cannot be empty.")
        return cleaned


class PipelineStepOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    order: int
    key: str
    label: str
    status: str
    skip_reason: str | None = None
    message: str | None = None
    log_offset: int = 0
    started_at: datetime | None = None
    finished_at: datetime | None = None


class PipelineRunDetail(BaseModel):
    id: str
    project_id: str
    status: str
    mode: str
    compute_backend: str = "local"
    accelerator: str = "cpu"
    slurm_job_id: str | None = None
    parameters: dict[str, Any] = Field(default_factory=dict)
    error_message: str | None = None
    cancel_requested: bool = False
    started_at: datetime | None = None
    finished_at: datetime | None = None
    created_at: datetime
    steps: list[PipelineStepOut] = Field(default_factory=list)


class ProjectSummary(BaseModel):
    id: str
    name: str
    description: str
    is_demo: bool
    input_type: str
    mode: str
    status: str
    storage_bytes: int
    sample_count: int
    expires_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ProjectDetail(ProjectSummary):
    owner_id: str | None = None
    parameters: dict[str, Any] = Field(default_factory=dict)
    samples: list[str] = Field(default_factory=list)
    latest_run: PipelineRunDetail | None = None
    steps: list[PipelineStepOut] = Field(default_factory=list)


class ProjectListResponse(BaseModel):
    items: list[ProjectSummary]
    demo_project_id: str | None = None


class RunProjectRequest(BaseModel):
    parameters: dict[str, Any] = Field(default_factory=dict)


class ProjectStepsResponse(BaseModel):
    project_id: str
    project_status: str
    run: PipelineRunDetail | None = None
    steps: list[PipelineStepOut] = Field(default_factory=list)


class ProjectLogsResponse(BaseModel):
    project_id: str
    offset: int
    next_offset: int
    total_lines: int
    lines: list[str]
    status: str
