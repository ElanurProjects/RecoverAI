
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.database import get_db
from app.domain.models import User
from app.services.resilience_engine import (
    assess_platform_resilience,
    assess_service_resilience,
)


router = APIRouter(
    prefix="/resilience",
    tags=["Infrastructure Resilience Assessment"],
)


@router.get("/assessment")
def get_platform_resilience(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return assess_platform_resilience(
        db=db,
        tenant_id=current_user.tenant_id,
    )


@router.get("/services/{service_name}")
def get_service_resilience(
    service_name: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = assess_service_resilience(
        db=db,
        tenant_id=current_user.tenant_id,
        service_name=service_name,
    )

    if result is None:
        raise HTTPException(
            status_code=404,
            detail=f"Service '{service_name}' was not found",
        )

    return result
