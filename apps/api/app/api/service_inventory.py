
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.database import get_db
from app.domain.models import User
from app.schemas.services import (
    DependencyCreate,
    DependencyResponse,
    ServiceCreate,
    ServiceResponse,
)
from app.services.service_inventory import (
    create_dependency,
    create_service,
    list_dependencies,
    list_services,
)

router = APIRouter(
    prefix="/inventory",
    tags=["Service Inventory"],
)


@router.post(
    "/services",
    response_model=ServiceResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_service(
    request: ServiceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return create_service(
            db=db,
            tenant_id=current_user.tenant_id,
            service_data=request.model_dump(),
        )
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A service with this name already exists in this tenant.",
        )


@router.get(
    "/services",
    response_model=list[ServiceResponse],
)
def get_services(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list_services(
        db=db,
        tenant_id=current_user.tenant_id,
    )


@router.get(
    "/services/{service_id}",
    response_model=ServiceResponse,
)
def get_service_details(
    service_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from app.services.service_inventory import get_service

    service = get_service(
        db=db,
        tenant_id=current_user.tenant_id,
        service_id=service_id,
    )

    if service is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Service not found.",
        )

    return service


@router.post(
    "/dependencies",
    response_model=DependencyResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_dependency(
    request: DependencyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return create_dependency(
            db=db,
            tenant_id=current_user.tenant_id,
            dependency_data=request.model_dump(),
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This dependency already exists.",
        )


@router.get(
    "/dependencies",
    response_model=list[DependencyResponse],
)
def get_dependencies(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list_dependencies(
        db=db,
        tenant_id=current_user.tenant_id,
    )
