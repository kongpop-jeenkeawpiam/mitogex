from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utcnow


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    owner_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    input_type: Mapped[str] = mapped_column(String(32), nullable=False, default="auto")
    mode: Mapped[str] = mapped_column(String(32), nullable=False, default="quick")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="created")
    parameters_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    storage_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )

    owner = relationship("User", back_populates="projects")
    files = relationship(
        "ProjectFile",
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="ProjectFile.filename",
    )
    upload_sessions = relationship(
        "UploadSession",
        back_populates="project",
        cascade="all, delete-orphan",
    )
    runs = relationship(
        "PipelineRun",
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="PipelineRun.created_at.desc()",
    )
    shares = relationship(
        "ShareLink",
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="ShareLink.created_at.desc()",
    )
