from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.schemas.admin import ComputeCapabilitiesResponse
from app.services import admin_service

router = APIRouter(prefix="/compute", tags=["compute"])


@router.get("/capabilities", response_model=ComputeCapabilitiesResponse)
def get_compute_capabilities(
    settings: Settings = Depends(get_settings),
) -> ComputeCapabilitiesResponse:
    return admin_service.get_compute_capabilities(settings)
