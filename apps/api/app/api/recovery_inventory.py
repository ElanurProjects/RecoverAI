
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.database import get_db
from app.domain.models import User
from app.schemas.recovery_inventory import (
    DataDomainCreate,
    DataDomainDependencyCreate,
    DataDomainDependencyResponse,
    DataDomainResponse,
    DataDomainUpdate,
    ProductDependencyCreate,
    ProductDependencyResponse,
    ProductInstanceCreate,
    ProductInstanceResponse,
    ProductInstanceUpdate,
    SiteCreate,
    SiteResponse,
    SiteUpdate,
)
from app.services import recovery_inventory as inventory


router = APIRouter(
    prefix="/recovery-inventory",
    tags=["Recovery Inventory"],
)


def _handle_integrity_error(db: Session, detail: str):
    db.rollback()
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=detail,
    )


def _handle_value_error(exc: ValueError):
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=str(exc),
    )


# ---------------------------------------------------------------------
# Sites
# ---------------------------------------------------------------------

@router.post(
    "/sites",
    response_model=SiteResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_site(
    request: SiteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return inventory.create_site(
            db,
            current_user.tenant_id,
            request.model_dump(),
        )
    except ValueError as exc:
        _handle_value_error(exc)
    except IntegrityError:
        _handle_integrity_error(db, "Site could not be created because of a data conflict.")


@router.get("/sites", response_model=list[SiteResponse])
def get_sites(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return inventory.list_sites(db, current_user.tenant_id)


@router.get("/sites/{site_id}", response_model=SiteResponse)
def get_site(
    site_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = inventory.get_site(db, current_user.tenant_id, site_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Site not found.")
    return record


@router.patch("/sites/{site_id}", response_model=SiteResponse)
def update_site(
    site_id: UUID,
    request: SiteUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        record = inventory.update_site(
            db,
            current_user.tenant_id,
            site_id,
            request.model_dump(exclude_unset=True),
        )
        if record is None:
            raise HTTPException(status_code=404, detail="Site not found.")
        return record
    except ValueError as exc:
        _handle_value_error(exc)
    except IntegrityError:
        _handle_integrity_error(db, "Site update conflicts with existing records.")


# ---------------------------------------------------------------------
# Product instances
# ---------------------------------------------------------------------

@router.post(
    "/products",
    response_model=ProductInstanceResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_product(
    request: ProductInstanceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return inventory.create_product(
            db,
            current_user.tenant_id,
            request.model_dump(),
        )
    except ValueError as exc:
        _handle_value_error(exc)
    except IntegrityError:
        _handle_integrity_error(db, "Product instance could not be created.")


@router.get("/products", response_model=list[ProductInstanceResponse])
def get_products(
    site_id: UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if site_id is not None and inventory.get_site(
        db,
        current_user.tenant_id,
        site_id,
    ) is None:
        raise HTTPException(status_code=404, detail="Site not found.")

    return inventory.list_products(
        db,
        current_user.tenant_id,
        site_id,
    )


@router.get("/products/{product_id}", response_model=ProductInstanceResponse)
def get_product(
    product_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = inventory.get_product(db, current_user.tenant_id, product_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Product instance not found.")
    return record


@router.patch("/products/{product_id}", response_model=ProductInstanceResponse)
def update_product(
    product_id: UUID,
    request: ProductInstanceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        record = inventory.update_product(
            db,
            current_user.tenant_id,
            product_id,
            request.model_dump(exclude_unset=True),
        )
        if record is None:
            raise HTTPException(status_code=404, detail="Product instance not found.")
        return record
    except ValueError as exc:
        _handle_value_error(exc)
    except IntegrityError:
        _handle_integrity_error(db, "Product update conflicts with existing records.")


# ---------------------------------------------------------------------
# Data domains
# ---------------------------------------------------------------------

@router.post(
    "/data-domains",
    response_model=DataDomainResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_data_domain(
    request: DataDomainCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return inventory.create_data_domain(
            db,
            current_user.tenant_id,
            request.model_dump(),
        )
    except ValueError as exc:
        _handle_value_error(exc)
    except IntegrityError:
        _handle_integrity_error(db, "Data domain could not be created.")


@router.get("/data-domains", response_model=list[DataDomainResponse])
def get_data_domains(
    site_id: UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if site_id is not None and inventory.get_site(
        db,
        current_user.tenant_id,
        site_id,
    ) is None:
        raise HTTPException(status_code=404, detail="Site not found.")

    return inventory.list_data_domains(
        db,
        current_user.tenant_id,
        site_id,
    )


@router.get(
    "/data-domains/{data_domain_id}",
    response_model=DataDomainResponse,
)
def get_data_domain(
    data_domain_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = inventory.get_data_domain(
        db,
        current_user.tenant_id,
        data_domain_id,
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Data domain not found.")
    return record


@router.patch(
    "/data-domains/{data_domain_id}",
    response_model=DataDomainResponse,
)
def update_data_domain(
    data_domain_id: UUID,
    request: DataDomainUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        record = inventory.update_data_domain(
            db,
            current_user.tenant_id,
            data_domain_id,
            request.model_dump(exclude_unset=True),
        )
        if record is None:
            raise HTTPException(status_code=404, detail="Data domain not found.")
        return record
    except ValueError as exc:
        _handle_value_error(exc)
    except IntegrityError:
        _handle_integrity_error(db, "Data-domain update conflicts with existing records.")


# ---------------------------------------------------------------------
# Product dependencies
# ---------------------------------------------------------------------

@router.post(
    "/product-dependencies",
    response_model=ProductDependencyResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_product_dependency(
    request: ProductDependencyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return inventory.create_product_dependency(
            db,
            current_user.tenant_id,
            request.model_dump(),
        )
    except ValueError as exc:
        _handle_value_error(exc)
    except IntegrityError:
        _handle_integrity_error(db, "Product dependency already exists or is invalid.")


@router.get(
    "/product-dependencies",
    response_model=list[ProductDependencyResponse],
)
def get_product_dependencies(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return inventory.list_product_dependencies(db, current_user.tenant_id)


# ---------------------------------------------------------------------
# Data-domain dependencies
# ---------------------------------------------------------------------

@router.post(
    "/data-domain-dependencies",
    response_model=DataDomainDependencyResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_data_domain_dependency(
    request: DataDomainDependencyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return inventory.create_data_domain_dependency(
            db,
            current_user.tenant_id,
            request.model_dump(),
        )
    except ValueError as exc:
        _handle_value_error(exc)
    except IntegrityError:
        _handle_integrity_error(db, "Data-domain dependency already exists or is invalid.")


@router.get(
    "/data-domain-dependencies",
    response_model=list[DataDomainDependencyResponse],
)
def get_data_domain_dependencies(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return inventory.list_data_domain_dependencies(db, current_user.tenant_id)
