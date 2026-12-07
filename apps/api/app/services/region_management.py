
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.models import Region, Service


def create_region(
    db: Session,
    tenant_id: str,
    region_data: dict,
) -> Region:
    name = region_data["name"].strip()
    code = region_data["code"].strip().upper()

    duplicate_statement = select(Region.id).where(
        Region.tenant_id == tenant_id,
        (
            func.lower(Region.name) == name.lower()
        ) | (
            func.upper(Region.code) == code
        ),
    )

    if db.execute(duplicate_statement).scalar_one_or_none():
        raise ValueError(
            "A region with this name or code already exists in the tenant."
        )

    region = Region(
        tenant_id=tenant_id,
        **{
            **region_data,
            "name": name,
            "code": code,
        },
    )

    db.add(region)
    db.commit()
    db.refresh(region)

    return region


def list_regions(
    db: Session,
    tenant_id: str,
) -> list[Region]:
    statement = (
        select(Region)
        .where(Region.tenant_id == tenant_id)
        .order_by(Region.name)
    )

    return db.execute(statement).scalars().all()


def get_region(
    db: Session,
    tenant_id: str,
    region_id: UUID,
) -> Region | None:
    statement = select(Region).where(
        Region.id == region_id,
        Region.tenant_id == tenant_id,
    )

    return db.execute(statement).scalar_one_or_none()


def update_region(
    db: Session,
    tenant_id: str,
    region_id: UUID,
    update_data: dict,
) -> Region | None:
    region = get_region(
        db=db,
        tenant_id=tenant_id,
        region_id=region_id,
    )

    if region is None:
        return None

    non_nullable_fields = {
        "name",
        "code",
        "status",
        "recovery_mode",
    }

    for field in non_nullable_fields:
        if field in update_data and update_data[field] is None:
            raise ValueError(f"{field} cannot be null.")

    if "name" in update_data:
        update_data["name"] = update_data["name"].strip()

    if "code" in update_data:
        update_data["code"] = update_data["code"].strip().upper()

    new_name = update_data.get("name", region.name)
    new_code = update_data.get("code", region.code)

    duplicate_statement = select(Region.id).where(
        Region.tenant_id == tenant_id,
        Region.id != region_id,
        (
            func.lower(Region.name) == new_name.lower()
        ) | (
            func.upper(Region.code) == new_code.upper()
        ),
    )

    if db.execute(duplicate_statement).scalar_one_or_none():
        raise ValueError(
            "A region with this name or code already exists in the tenant."
        )

    for field, value in update_data.items():
        setattr(region, field, value)

    db.commit()
    db.refresh(region)

    return region


def assign_service_to_region(
    db: Session,
    tenant_id: str,
    region_id: UUID,
    service_id: UUID,
) -> Service | None:
    region = get_region(
        db=db,
        tenant_id=tenant_id,
        region_id=region_id,
    )

    if region is None:
        return None

    service = db.execute(
        select(Service).where(
            Service.id == service_id,
            Service.tenant_id == tenant_id,
        )
    ).scalar_one_or_none()

    if service is None:
        return None

    service.region_id = region.id

    db.commit()
    db.refresh(service)

    return service
