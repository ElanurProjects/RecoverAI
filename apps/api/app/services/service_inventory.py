
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.models import Service, ServiceDependency
from app.services.dependency_lock import acquire_dependency_graph_lock


def create_service(
    db: Session,
    tenant_id: str,
    service_data: dict,
) -> Service:
    name = service_data["name"].strip()

    existing_statement = select(Service.id).where(
        Service.tenant_id == tenant_id,
        func.lower(Service.name) == name.lower(),
    )

    if db.execute(existing_statement).scalar_one_or_none():
        raise ValueError("A service with this name already exists in the tenant.")

    service = Service(
        tenant_id=tenant_id,
        **{**service_data, "name": name},
    )

    db.add(service)
    db.commit()
    db.refresh(service)
    return service


def list_services(db: Session, tenant_id: str) -> list[Service]:
    statement = (
        select(Service)
        .where(Service.tenant_id == tenant_id)
        .order_by(Service.created_at.desc())
    )
    return db.execute(statement).scalars().all()


def get_service(
    db: Session,
    tenant_id: str,
    service_id: UUID,
) -> Service | None:
    statement = select(Service).where(
        Service.id == service_id,
        Service.tenant_id == tenant_id,
    )
    return db.execute(statement).scalar_one_or_none()


def update_service(
    db: Session,
    tenant_id: str,
    service_id: UUID,
    update_data: dict,
) -> Service | None:
    service = get_service(db, tenant_id, service_id)

    if service is None:
        return None

    if "name" in update_data and update_data["name"] is not None:
        new_name = update_data["name"].strip()

        duplicate_statement = select(Service.id).where(
            Service.tenant_id == tenant_id,
            func.lower(Service.name) == new_name.lower(),
            Service.id != service_id,
        )

        if db.execute(duplicate_statement).scalar_one_or_none():
            raise ValueError(
                "A service with this name already exists in the tenant."
            )

        update_data["name"] = new_name

    for field, value in update_data.items():
        setattr(service, field, value)

    db.commit()
    db.refresh(service)
    return service


def delete_service(
    db: Session,
    tenant_id: str,
    service_id: UUID,
) -> bool:
    service = get_service(db, tenant_id, service_id)

    if service is None:
        return False

    db.delete(service)
    db.commit()
    return True


def _would_create_cycle(
    db: Session,
    tenant_id: str,
    dependency_service_id: UUID,
    dependent_service_id: UUID,
) -> bool:
    statement = select(
        ServiceDependency.dependency_service_id,
        ServiceDependency.dependent_service_id,
    ).where(ServiceDependency.tenant_id == tenant_id)

    edges = db.execute(statement).all()
    adjacency: dict[UUID, list[UUID]] = {}

    for source_id, target_id in edges:
        adjacency.setdefault(source_id, []).append(target_id)

    visited: set[UUID] = set()
    stack = [dependent_service_id]

    while stack:
        current_id = stack.pop()

        if current_id == dependency_service_id:
            return True

        if current_id in visited:
            continue

        visited.add(current_id)
        stack.extend(adjacency.get(current_id, []))

    return False


def create_dependency(
    db: Session,
    tenant_id: str,
    dependency_data: dict,
) -> ServiceDependency:
    dependency_service_id = dependency_data["dependency_service_id"]
    dependent_service_id = dependency_data["dependent_service_id"]

    if dependency_service_id == dependent_service_id:
        raise ValueError("A service cannot depend on itself.")

    service_ids = {
        dependency_service_id,
        dependent_service_id,
    }

    statement = select(Service.id).where(
        Service.tenant_id == tenant_id,
        Service.id.in_(service_ids),
    )

    existing_ids = set(db.execute(statement).scalars().all())

    if existing_ids != service_ids:
        raise ValueError("Both services must exist in the current tenant.")

    acquire_dependency_graph_lock(db, tenant_id, "service")

    if _would_create_cycle(
        db,
        tenant_id,
        dependency_service_id,
        dependent_service_id,
    ):
        raise ValueError(
            "This dependency would create a cycle in the service graph."
        )

    dependency = ServiceDependency(
        tenant_id=tenant_id,
        **dependency_data,
    )

    db.add(dependency)
    db.commit()
    db.refresh(dependency)
    return dependency


def list_dependencies(
    db: Session,
    tenant_id: str,
) -> list[ServiceDependency]:
    statement = (
        select(ServiceDependency)
        .where(ServiceDependency.tenant_id == tenant_id)
        .order_by(ServiceDependency.created_at.desc())
    )
    return db.execute(statement).scalars().all()
