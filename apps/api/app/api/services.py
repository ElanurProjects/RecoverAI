
# RecoverAI - Tenant-Aware Service Dependency API

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.database import get_db
from app.domain.models import User
from app.services.service_dependency_engine import (
    get_tenant_dependency_map,
    analyze_tenant_service_impact,
)

router = APIRouter(
    prefix="/services",
    tags=["Service Dependency Mapping"],
)


@router.get("/dependencies")
def get_service_dependencies(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return the authenticated tenant's service dependency map."""

    return get_tenant_dependency_map(
        db=db,
        tenant_id=current_user.tenant_id,
    )


@router.get("/dependencies/{service_name}/impact")
def get_service_impact(
    service_name: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Analyze direct and indirect impact within the current tenant."""

    result = analyze_tenant_service_impact(
        db=db,
        tenant_id=current_user.tenant_id,
        service_name=service_name,
    )

    if result is None:
        raise HTTPException(
            status_code=404,
            detail=f"Service '{service_name}' was not found.",
        )

    return result
