
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.database import get_db
from app.domain.models import Region, Service, User
from app.schemas.regional_architecture import RegionalArchitectureResponse
from app.schemas.regional_governance import (
    RegionalRecoveryDecisionRequest,
    RegionalRecoveryDecisionResponse,
)
from app.schemas.regions import (
    RegionCreate,
    RegionResponse,
    RegionUpdate,
)
from app.schemas.services import ServiceResponse
from app.services.region_management import (
    assign_service_to_region,
    create_region,
    get_region,
    list_regions,
    update_region,
)
from app.services.regional_architecture_engine import (
    analyze_regional_architecture,
)
from app.services.regional_recovery_governance import (
    assess_regional_recovery_decision,
)

router = APIRouter(
    prefix="/regions",
    tags=["Regions"],
)


@router.post(
    "",
    response_model=RegionResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_region(
    request: RegionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return create_region(
            db=db,
            tenant_id=current_user.tenant_id,
            region_data=request.model_dump(),
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A region with this name or code already exists.",
        ) from exc


@router.get(
    "",
    response_model=list[RegionResponse],
)
def get_regions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list_regions(
        db=db,
        tenant_id=current_user.tenant_id,
    )


@router.get(
    "/architecture",
    response_model=RegionalArchitectureResponse,
)
def get_regional_architecture(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Return a tenant-scoped regional architecture assessment.

    This endpoint analyzes configured regions, service
    dependencies, cross-region impact, and potential
    critical dependency hubs.

    It does not execute failover or modify infrastructure.
    """
    try:
        return analyze_regional_architecture(
            db=db,
            tenant_id=current_user.tenant_id,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Regional architecture assessment failed.",
        ) from exc



@router.post(
    "/recovery-decision",
    response_model=RegionalRecoveryDecisionResponse,
)
def evaluate_regional_recovery_decision(
    request: RegionalRecoveryDecisionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Evaluate a tenant-scoped failover/failback proposal without execution."""
    try:
        source_id = UUID(request.source_region_id)
        target_id = UUID(request.target_region_id)
        service_ids = [UUID(item) for item in request.affected_service_ids]
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Region and service identifiers must be valid UUIDs.",
        ) from exc

    if len(set(service_ids)) != len(service_ids):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Affected service identifiers must be unique.",
        )

    tenant_id = current_user.tenant_id

    source_region = (
        db.query(Region)
        .filter(
            Region.id == source_id,
            Region.tenant_id == tenant_id,
        )
        .first()
    )
    target_region = (
        db.query(Region)
        .filter(
            Region.id == target_id,
            Region.tenant_id == tenant_id,
        )
        .first()
    )

    if source_region is None or target_region is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source or target region was not found for this tenant.",
        )

    services = (
        db.query(Service)
        .filter(
            Service.tenant_id == tenant_id,
            Service.id.in_(service_ids),
        )
        .all()
    )

    if len(services) != len(service_ids):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or more affected services were not found for this tenant.",
        )

    result = assess_regional_recovery_decision(
        action=request.action,
        source_region={
            "id": str(source_region.id),
            "name": source_region.name,
            "status": source_region.status,
        },
        target_region={
            "id": str(target_region.id),
            "name": target_region.name,
            "status": target_region.status,
            "recovery_mode": target_region.recovery_mode,
        },
        affected_services=[
            {
                "id": str(service.id),
                "name": service.name,
                "region_id": (
                    str(service.region_id)
                    if service.region_id is not None
                    else None
                ),
            }
            for service in services
        ],
        evidence=request.evidence,
        approvals=request.approvals,
    )

    return result

@router.get(
    "/{region_id}",
    response_model=RegionResponse,
)
def get_region_details(
    region_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    region = get_region(
        db=db,
        tenant_id=current_user.tenant_id,
        region_id=region_id,
    )

    if region is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Region not found.",
        )

    return region


@router.patch(
    "/{region_id}",
    response_model=RegionResponse,
)
def update_region_details(
    region_id: UUID,
    request: RegionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    update_data = request.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one field must be provided.",
        )

    try:
        region = update_region(
            db=db,
            tenant_id=current_user.tenant_id,
            region_id=region_id,
            update_data=update_data,
        )
    except ValueError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The region update conflicts with existing records.",
        ) from exc

    if region is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Region not found.",
        )

    return region


@router.post(
    "/{region_id}/services/{service_id}",
    response_model=ServiceResponse,
)
def assign_service(
    region_id: UUID,
    service_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = assign_service_to_region(
        db=db,
        tenant_id=current_user.tenant_id,
        region_id=region_id,
        service_id=service_id,
    )

    if service is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Region or service not found in this tenant.",
        )

    return service

