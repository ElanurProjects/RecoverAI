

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
