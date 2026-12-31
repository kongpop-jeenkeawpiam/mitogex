from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class UploadInitRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    total_size: int = Field(ge=0)
    chunk_size: int = Field(default=2 * 1024 * 1024, ge=1024, le=64 * 1024 * 1024)
    sha256: str | None = Field(default=None, max_length=64)

    @field_validator("sha256")
    @classmethod
    def validate_sha256(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return None
        cleaned = value.strip().lower()
        if len(cleaned) != 64 or any(c not in "0123456789abcdef" for c in cleaned):
            raise ValueError("sha256 must be a valid 64-character hexadecimal string.")
        return cleaned


class UploadInitResponse(BaseModel):
    upload_id: str
    chunk_size: int
    uploaded_bytes: int
    total_size: int
    status: str


class UploadChunkResponse(BaseModel):
    upload_id: str
    uploaded_bytes: int
    total_size: int
    progress: float


class ProjectFileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    file_type: str
    sample_name: str
    read_pair: str | None = None
    size_bytes: int
    sha256: str | None = None
    created_at: datetime


class SamplePairingItem(BaseModel):
    sample_name: str
    input_type: str
    r1_file: str | None = None
    r2_file: str | None = None
    unpaired_files: list[str] = Field(default_factory=list)
    bam_file: str | None = None
    bai_file: str | None = None
    complete: bool
    status_note: str


class PairingSummary(BaseModel):
    detected_input_type: str
    samples: list[SamplePairingItem]
    warnings: list[str]


class UploadCompleteResponse(BaseModel):
    file: ProjectFileOut
    pairing: PairingSummary


class ProjectFilesResponse(BaseModel):
    files: list[ProjectFileOut]
    detected_input_type: str
    samples: list[SamplePairingItem]
    warnings: list[str]
