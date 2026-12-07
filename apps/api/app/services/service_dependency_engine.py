
# RecoverAI - Tenant-Aware Service Dependency Engine

from collections import deque

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.models import Service, ServiceDependency


def get_tenant_dependency_map(
    db: Session,
    tenant_id: str,
) -> dict:
    """
    Build a dependency map using only the current tenant's
    services and dependency records.

    Direction:
        dependency -> service that depends on it
    """

    services = db.execute(
        select(Service)
        .where(Service.tenant_id == tenant_id)
        .order_by(Service.name)
    ).scalars().all()

    dependencies = db.execute(
        select(ServiceDependency)
        .where(ServiceDependency.tenant_id == tenant_id)
    ).scalars().all()

    service_names = {
        service.id: service.name
        for service in services
    }

    dependency_records = []

    for item in dependencies:
        dependency_name = service_names.get(
            item.dependency_service_id
        )
        dependent_name = service_names.get(
            item.dependent_service_id
        )

        if dependency_name is None or dependent_name is None:
            continue

        dependency_records.append(
            {
                "dependency": dependency_name,
                "dependent_service": dependent_name,
                "dependency_id": str(item.dependency_service_id),
                "dependent_service_id": str(item.dependent_service_id),
            }
        )

    return {
        "services": sorted(service_names.values()),
        "dependencies": dependency_records,
        "service_count": len(services),
        "dependency_count": len(dependency_records),
    }


def analyze_tenant_service_impact(
    db: Session,
    tenant_id: str,
    service_name: str,
):
    """
    Analyze direct and indirect service impact using the
    current tenant's PostgreSQL dependency records.

    Breadth-first search ensures that the nearest dependency
    path is reported first.
    """

    normalized_name = service_name.strip().lower()

    services = db.execute(
        select(Service)
        .where(Service.tenant_id == tenant_id)
    ).scalars().all()

    service_by_id = {
        service.id: service
        for service in services
    }

    service_by_name = {
        service.name.strip().lower(): service
        for service in services
    }

    failed_service = service_by_name.get(normalized_name)

    if failed_service is None:
        return None

    dependency_records = db.execute(
        select(ServiceDependency)
        .where(ServiceDependency.tenant_id == tenant_id)
    ).scalars().all()

    # Build adjacency list:
    # dependency service -> dependent services
    adjacency = {
        service.id: []
        for service in services
    }

    for item in dependency_records:
        if (
            item.dependency_service_id in service_by_id
            and item.dependent_service_id in service_by_id
        ):
            adjacency[item.dependency_service_id].append(
                item.dependent_service_id
            )

    visited = {failed_service.id}
    queue = deque([(failed_service.id, 0)])
    impacted_services = []

    while queue:
        current_service_id, depth = queue.popleft()

        for dependent_id in adjacency.get(current_service_id, []):
            if dependent_id in visited:
                continue

            visited.add(dependent_id)
            next_depth = depth + 1

            dependent_service = service_by_id[dependent_id]

            impacted_services.append(
                {
                    "service": dependent_service.name,
                    "dependency_depth": next_depth,
                    "impact_level": (
                        "direct" if next_depth == 1 else "indirect"
                    ),
                }
            )

            queue.append((dependent_id, next_depth))

    return {
        "failed_service": failed_service.name,
        "impacted_services": impacted_services,
        "impacted_count": len(impacted_services),
        "tenant_id": tenant_id,
        "analysis_basis": "tenant_database_dependency_map",
    }


# Legacy demo map retained temporarily for compatibility.
# New tenant-aware features should use the database functions above.

SERVICE_DEPENDENCIES = {
    "postgresql": ["customer-api"],
    "customer-api": [
        "payment-service",
        "notification-service",
    ],
    "redis": ["payment-service"],
    "payment-service": [],
    "notification-service": [],
}


def get_dependency_map():
    """Return the legacy demo dependency map."""

    services = sorted(
        set(SERVICE_DEPENDENCIES.keys())
        | {
            dependent
            for dependents in SERVICE_DEPENDENCIES.values()
            for dependent in dependents
        }
    )

    dependencies = []

    for dependency, dependents in SERVICE_DEPENDENCIES.items():
        for dependent in dependents:
            dependencies.append(
                {
                    "dependency": dependency,
                    "dependent_service": dependent,
                }
            )

    return {
        "services": services,
        "dependencies": dependencies,
        "service_count": len(services),
        "dependency_count": len(dependencies),
    }


def analyze_service_impact(service_name: str):
    """Legacy demo impact analysis. Use the tenant-aware function for customers."""

    normalized_name = service_name.strip().lower()

    if normalized_name not in SERVICE_DEPENDENCIES:
        return None

    visited = {normalized_name}
    queue = deque([(normalized_name, 0)])
    impacted_services = []

    while queue:
        current_service, depth = queue.popleft()

        for dependent in SERVICE_DEPENDENCIES[current_service]:
            if dependent in visited:
                continue

            visited.add(dependent)
            next_depth = depth + 1

            impacted_services.append(
                {
                    "service": dependent,
                    "dependency_depth": next_depth,
                    "impact_level": (
                        "direct" if next_depth == 1 else "indirect"
                    ),
                }
            )

            queue.append((dependent, next_depth))

    return {
        "failed_service": normalized_name,
        "impacted_services": impacted_services,
        "impacted_count": len(impacted_services),
    }


def build_dependency_safe_recovery_order(
    dependency_map: dict,
    services_to_recover: list[str],
    priority_by_service: dict | None = None,
):
    """
    Build a dependency-safe recovery order using topological sorting.

    Dependencies are restored before the services that depend on them.
    Priority scores are used only when multiple services are ready.

    If a dependency cycle exists, no recovery order is returned.
    """

    canonical_names = {
        name.strip().lower(): name
        for name in dependency_map.get("services", [])
    }

    nodes = {
        canonical_names[name.strip().lower()]
        for name in services_to_recover
        if (
            name
            and name.strip()
            and name.strip().lower() in canonical_names
        )
    }

    adjacency = {name: set() for name in nodes}
    in_degree = {name: 0 for name in nodes}

    for edge in dependency_map.get("dependencies", []):
        dependency = canonical_names.get(
            edge["dependency"].strip().lower()
        )
        dependent = canonical_names.get(
            edge["dependent_service"].strip().lower()
        )

        if (
            dependency in nodes
            and dependent in nodes
            and dependent not in adjacency[dependency]
        ):
            adjacency[dependency].add(dependent)
            in_degree[dependent] += 1

    priorities = {
        name.strip().lower(): score
        for name, score in (priority_by_service or {}).items()
    }

    def sort_key(name):
        return (
            -priorities.get(name.lower(), 0),
            name.lower(),
        )

    ready = sorted(
        [
            name
            for name, degree in in_degree.items()
            if degree == 0
        ],
        key=sort_key,
    )

    ordered = []

    while ready:
        current = ready.pop(0)
        ordered.append(current)

        for dependent in sorted(adjacency[current]):
            in_degree[dependent] -= 1

            if in_degree[dependent] == 0:
                ready.append(dependent)
                ready.sort(key=sort_key)

    blocked = sorted(
        [
            name
            for name, degree in in_degree.items()
            if degree > 0
        ],
        key=str.lower,
    )

    return {
        "ordered_services": ordered if not blocked else [],
        "cycle_detected": bool(blocked),
        "blocked_services": blocked,
        "total_services": len(nodes),
    }
