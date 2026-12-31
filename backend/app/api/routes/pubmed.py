from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.schemas.results import PubMedArticleResponse
from app.services.pubmed_service import pubmed_service

router = APIRouter(prefix="/pubmed", tags=["pubmed"])


@router.get("/{pmid}", response_model=PubMedArticleResponse)
async def get_pubmed_article(
    pmid: str,
    settings: Settings = Depends(get_settings),
) -> PubMedArticleResponse:
    data = await pubmed_service.lookup_pmid(pmid, settings)
    return PubMedArticleResponse(**data)
