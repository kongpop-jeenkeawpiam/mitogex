from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.project import ProjectDetail


class ShareCreateRequest(BaseModel):
    expires_in_days: int | None = Field(default=None, ge=1, le=365)


class ShareLinkOut(BaseModel):
    id: str
    token: str
    url: str
    project_id: str
    expires_at: datetime | None = None
    revoked_at: datetime | None = None
    is_active: bool
    created_at: datetime


class ShareListResponse(BaseModel):
    items: list[ShareLinkOut]


class PublicShareDetail(BaseModel):
    token: str
    project: ProjectDetail
    expires_at: datetime | None = None
    read_only: bool = True
