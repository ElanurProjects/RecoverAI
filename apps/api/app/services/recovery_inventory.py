
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.models import (
    DataDomain,
    DataDomainDependency,
    ProductDependency,
    ProductInstance,
    Region,
    Service,
    Site,
)
from app.services.dependency_lock import acquire_dependency_graph_lock


def _get_by_id(db: Session, model, tenant_id: str, record_id: UUID):
    statement = select(model).where(
        model.id == record_id,
        model.tenant_id == tenant_id,
    )
    return db.execute(statement).scalar_one_or_none()


def _validate_region(db: Session, tenant_id: str, region_id: UUID | None):
    if region_id is None:
        return
    if _get_by_id(db, Region, tenant_id, region_id) is None:
        raise ValueError("Region was not found in the current tenant.")


def _validate_service(db: Session, tenant_id: str, service_id: UUID | None):
    if service_id is None:
        return
    if _get_by_id(db, Service, tenant_id, service_id) is None:
        raise ValueError("Service was not found in the current tenant.")


def _validate_site(db: Session, tenant_id: str, site_id: UUID):
    if _get_by_id(db, Site, tenant_id, site_id) is None:
        raise ValueError("Site was not found in the current tenant.")


def _validate_product(
    db: Session,
    tenant_id: str,
    product_id: UUID | None,
    site_id: UUID,
):
    if product_id is None:
        return
    product = _get_by_id(db, ProductInstance, tenant_id, product_id)
    if product is None:
        raise ValueError("Product instance was not found in the current tenant.")
    if product.site_id != site_id:
        raise ValueError("Product instance must belong to the selected site.")


def _list_records(db: Session, model, tenant_id: str, site_id: UUID | None = None):
    statement = select(model).where(model.tenant_id == tenant_id)
    if site_id is not None:
        statement = statement.where(model.site_id == site_id)
    statement = statement.order_by(model.created_at.desc())
    return db.execute(statement).scalars().all()


def _update_record(db: Session, record, update_data: dict):
    for field, value in update_data.items():
        setattr(record, field, value)
    db.commit()
    db.refresh(record)
    return record


def create_site(db: Session, tenant_id: str, data: dict) -> Site:
    _validate_region(db, tenant_id, data.get("region_id"))

    code = data["code"].strip()
    name = data["name"].strip()

    duplicate = db.execute(
        select(Site.id).where(
            Site.tenant_id == tenant_id,
            func.lower(Site.code) == code.lower(),
        )
    ).scalar_one_or_none()

    if duplicate:
        raise ValueError("A site with this code already exists in the tenant.")

    site = Site(tenant_id=tenant_id, **{**data, "code": code, "name": name})
    db.add(site)
    db.commit()
    db.refresh(site)
    return site


def list_sites(db: Session, tenant_id: str):
    return _list_records(db, Site, tenant_id)


def get_site(db: Session, tenant_id: str, site_id: UUID):
    return _get_by_id(db, Site, tenant_id, site_id)


def update_site(db: Session, tenant_id: str, site_id: UUID, data: dict):
    site = get_site(db, tenant_id, site_id)
    if site is None:
        return None

    if "region_id" in data:
        _validate_region(db, tenant_id, data["region_id"])

    if data.get("code"):
        code = data["code"].strip()
        duplicate = db.execute(
            select(Site.id).where(
                Site.tenant_id == tenant_id,
                func.lower(Site.code) == code.lower(),
                Site.id != site_id,
            )
        ).scalar_one_or_none()
        if duplicate:
            raise ValueError("A site with this code already exists in the tenant.")
        data["code"] = code

    if data.get("name"):
        data["name"] = data["name"].strip()

    return _update_record(db, site, data)


def create_product(
    db: Session,
    tenant_id: str,
    data: dict,
) -> ProductInstance:
    _validate_site(db, tenant_id, data["site_id"])
    _validate_service(db, tenant_id, data.get("service_id"))
    _validate_region(db, tenant_id, data.get("region_id"))

    key = data["product_key"].strip()
    duplicate = db.execute(
        select(ProductInstance.id).where(
            ProductInstance.tenant_id == tenant_id,
            ProductInstance.site_id == data["site_id"],
            func.lower(ProductInstance.product_key) == key.lower(),
        )
    ).scalar_one_or_none()

    if duplicate:
        raise ValueError("This product key already exists in the selected site.")

    product = ProductInstance(
        tenant_id=tenant_id,
        **{**data, "product_key": key, "product_name": data["product_name"].strip()},
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


def list_products(
    db: Session,
    tenant_id: str,
    site_id: UUID | None = None,
):
    return _list_records(db, ProductInstance, tenant_id, site_id)


def get_product(db: Session, tenant_id: str, product_id: UUID):
    return _get_by_id(db, ProductInstance, tenant_id, product_id)


def update_product(
    db: Session,
    tenant_id: str,
    product_id: UUID,
    data: dict,
):
    product = get_product(db, tenant_id, product_id)
    if product is None:
        return None

    site_id = data.get("site_id", product.site_id)
    _validate_site(db, tenant_id, site_id)

    if "service_id" in data:
        _validate_service(db, tenant_id, data["service_id"])
    if "region_id" in data:
        _validate_region(db, tenant_id, data["region_id"])

    if "product_key" in data and data["product_key"] is not None:
        key = data["product_key"].strip()
        duplicate = db.execute(
            select(ProductInstance.id).where(
                ProductInstance.tenant_id == tenant_id,
                ProductInstance.site_id == site_id,
                func.lower(ProductInstance.product_key) == key.lower(),
                ProductInstance.id != product_id,
            )
        ).scalar_one_or_none()
        if duplicate:
            raise ValueError("This product key already exists in the selected site.")
        data["product_key"] = key

    if "product_name" in data and data["product_name"] is not None:
        data["product_name"] = data["product_name"].strip()

    return _update_record(db, product, data)


def create_data_domain(
    db: Session,
    tenant_id: str,
    data: dict,
) -> DataDomain:
    _validate_site(db, tenant_id, data["site_id"])
    _validate_product(
        db,
        tenant_id,
        data.get("product_instance_id"),
        data["site_id"],
    )

    code = data["code"].strip()
    duplicate = db.execute(
        select(DataDomain.id).where(
            DataDomain.tenant_id == tenant_id,
            DataDomain.site_id == data["site_id"],
            func.lower(DataDomain.code) == code.lower(),
        )
    ).scalar_one_or_none()

    if duplicate:
        raise ValueError("This data-domain code already exists in the selected site.")

    record = DataDomain(
        tenant_id=tenant_id,
        **{**data, "code": code, "name": data["name"].strip()},
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def list_data_domains(
    db: Session,
    tenant_id: str,
    site_id: UUID | None = None,
):
    return _list_records(db, DataDomain, tenant_id, site_id)


def get_data_domain(db: Session, tenant_id: str, data_domain_id: UUID):
    return _get_by_id(db, DataDomain, tenant_id, data_domain_id)


def update_data_domain(
    db: Session,
    tenant_id: str,
    data_domain_id: UUID,
    data: dict,
):
    record = get_data_domain(db, tenant_id, data_domain_id)
    if record is None:
        return None

    site_id = data.get("site_id", record.site_id)
    product_id = data.get("product_instance_id", record.product_instance_id)

    _validate_site(db, tenant_id, site_id)
    _validate_product(db, tenant_id, product_id, site_id)

    if "code" in data and data["code"] is not None:
        code = data["code"].strip()
        duplicate = db.execute(
            select(DataDomain.id).where(
                DataDomain.tenant_id == tenant_id,
                DataDomain.site_id == site_id,
                func.lower(DataDomain.code) == code.lower(),
                DataDomain.id != data_domain_id,
            )
        ).scalar_one_or_none()
        if duplicate:
            raise ValueError("This data-domain code already exists in the selected site.")
        data["code"] = code

    if "name" in data and data["name"] is not None:
        data["name"] = data["name"].strip()

    return _update_record(db, record, data)


def _would_create_cycle(
    db: Session,
    model,
    tenant_id: str,
    source_field: str,
    target_field: str,
    source_id: UUID,
    target_id: UUID,
) -> bool:
    statement = select(
        getattr(model, source_field),
        getattr(model, target_field),
    ).where(model.tenant_id == tenant_id)

    adjacency: dict[UUID, list[UUID]] = {}
    for source, target in db.execute(statement).all():
        adjacency.setdefault(source, []).append(target)

    visited: set[UUID] = set()
    stack = [target_id]

    while stack:
        current = stack.pop()
        if current == source_id:
            return True
        if current in visited:
            continue
        visited.add(current)
        stack.extend(adjacency.get(current, []))

    return False


def create_product_dependency(
    db: Session,
    tenant_id: str,
    data: dict,
) -> ProductDependency:
    source_id = data["dependency_product_id"]
    target_id = data["dependent_product_id"]

    if source_id == target_id:
        raise ValueError("A product cannot depend on itself.")

    for product_id in (source_id, target_id):
        if get_product(db, tenant_id, product_id) is None:
            raise ValueError("Both products must exist in the current tenant.")

    acquire_dependency_graph_lock(db, tenant_id, "product")

    acquire_dependency_graph_lock(db, tenant_id, "data_domain")

    if _would_create_cycle(
        db,
        ProductDependency,
        tenant_id,
        "dependency_product_id",
        "dependent_product_id",
        source_id,
        target_id,
    ):
        raise ValueError("This dependency would create a product dependency cycle.")

    record = ProductDependency(tenant_id=tenant_id, **data)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def list_product_dependencies(db: Session, tenant_id: str):
    return _list_records(db, ProductDependency, tenant_id)


def create_data_domain_dependency(
    db: Session,
    tenant_id: str,
    data: dict,
) -> DataDomainDependency:
    source_id = data["dependency_data_domain_id"]
    target_id = data["dependent_data_domain_id"]

    if source_id == target_id:
        raise ValueError("A data domain cannot depend on itself.")

    for record_id in (source_id, target_id):
        if get_data_domain(db, tenant_id, record_id) is None:
            raise ValueError("Both data domains must exist in the current tenant.")

    if _would_create_cycle(
        db,
        DataDomainDependency,
        tenant_id,
        "dependency_data_domain_id",
        "dependent_data_domain_id",
        source_id,
        target_id,
    ):
        raise ValueError("This dependency would create a data-domain dependency cycle.")

    record = DataDomainDependency(tenant_id=tenant_id, **data)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def list_data_domain_dependencies(db: Session, tenant_id: str):
    return _list_records(db, DataDomainDependency, tenant_id)
