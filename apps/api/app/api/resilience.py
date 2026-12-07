
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.database import get_db
from app.domain.models import User
from app.schemas.resilience import (
    PlatformResilienceAssessment,
    ServiceResilienceAssessment,
)
from app.services.resilience_engine import (
    assess_platform_resilience,
    assess_service_resilience,
)


router = APIRouter(
    prefix="/resilience",
    tags=["Infrastructure Resilience Assessment"],
)


@router.get(
    "/assessment",
    response_model=PlatformResilienceAssessment,
)
def get_platform_resilience(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Return tenant-scoped platform resilience assessment.

    Regional priority and risk concentration are derived from configured
    service inventory and dependency data. They are not live infrastructure
    health checks or predictions of regional failure probability.
    """
    result = assess_platform_resilience(
        db=db,
        tenant_id=current_user.tenant_id,
    )

    if result is None:
        raise HTTPException(
            status_code=500,
            detail="Platform resilience assessment could not be generated",
        )

    return result


@router.get(
    "/services/{service_name}",
    response_model=ServiceResilienceAssessment,
)
def get_service_resilience(
    service_name: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Return resilience assessment for one service in the current tenant.
    """
    normalized_service_name = service_name.strip()

    if not normalized_service_name:
        raise HTTPException(
            status_code=400,
            detail="Service name cannot be empty",
        )

    result = assess_service_resilience(
        db=db,
        tenant_id=current_user.tenant_id,
        service_name=normalized_service_name,
    )

    if result is None:
        raise HTTPException(
            status_code=404,
            detail=f"Service '{normalized_service_name}' was not found",
        )

    return result
