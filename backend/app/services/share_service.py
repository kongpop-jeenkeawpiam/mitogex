from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import generate_share_token
from app.db.base import utcnow
from app.models.project import Project
from app.models.share import ShareLink
from app.models.user import User
from app.schemas.share import ShareCreateRequest, ShareLinkOut, ShareListResponse


def _normalize_dt(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _is_share_active(link: ShareLink) -> bool:
    if link.revoked_at is not None:
        return False
    expires_at = _normalize_dt(link.expires_at)
    if expires_at is not None and expires_at <= utcnow():
        return False
    return True


def _serialize_share(link: ShareLink, settings: Settings) -> ShareLinkOut:
    base = settings.public_base_url.rstrip("/")
    url = f"{base}/share/{link.token}" if base else f"/share/{link.token}"
    return ShareLinkOut(
        id=link.id,
        token=link.token,
        url=url,
        project_id=link.project_id,
        expires_at=link.expires_at,
        revoked_at=link.revoked_at,
        is_active=_is_share_active(link),
        created_at=link.created_at,
    )


def create_share_link(
    db: Session,
    project: Project,
    user: User,
    payload: ShareCreateRequest,
    settings: Settings,
) -> ShareLinkOut:
    expires_at = (
        utcnow() + timedelta(days=payload.expires_in_days)
        if payload.expires_in_days is not None
        else None
    )
    link = ShareLink(
        token=generate_share_token(),
        project_id=project.id,
        created_by=user.id,
        expires_at=expires_at,
    )
    db.add(link)
    db.commit()
    db.refresh(link)
    return _serialize_share(link, settings)


def list_share_links(
    db: Session,
    project: Project,
    settings: Settings,
) -> ShareListResponse:
    links = list(
        db.scalars(
            select(ShareLink)
            .where(ShareLink.project_id == project.id)
            .order_by(ShareLink.created_at.desc())
        )
    )
    return ShareListResponse(items=[_serialize_share(link, settings) for link in links])


def revoke_share_link(
    db: Session,
    project: Project,
    share_id: str,
    settings: Settings,
) -> ShareLinkOut:
    link = db.scalar(
        select(ShareLink).where(
            ShareLink.id == share_id,
            ShareLink.project_id == project.id,
        )
    )
    if link is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Share link not found.",
        )
    if link.revoked_at is None:
        link.revoked_at = utcnow()
        db.add(link)
        db.commit()
        db.refresh(link)
    return _serialize_share(link, settings)


def resolve_active_share(db: Session, token: str) -> tuple[ShareLink, Project]:
    link = db.scalar(select(ShareLink).where(ShareLink.token == token))
    if link is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Share link not found.",
        )
    if link.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This share link has been revoked.",
        )
    expires_at = _normalize_dt(link.expires_at)
    if expires_at is not None and expires_at <= utcnow():
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This share link has expired.",
        )

    project = db.get(Project, link.project_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shared project no longer exists.",
        )
    return link, project
