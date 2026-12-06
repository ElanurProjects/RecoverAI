

# RecoverAI - Tenant-Aware Disaster Simulation Engine

from sqlalchemy.orm import Session

from app.services.service_dependency_engine import (
    get_tenant_dependency_map,
    analyze_tenant_service_impact,
)


def simulate_disaster(
    db: Session,
    tenant_id: str,
    failed_services: list[str],
):
    """
    Simulate a multi-service failure using the current tenant's
    database-backed service dependency map.

    This function performs simulation only.
    It does not execute failover or modify infrastructure.
    """

    normalized_services = list(
        dict.fromkeys(
            service.strip().lower()
            for service in failed_services
            if service and service.strip()
        )
    )

    if not normalized_services:
        return None

    dependency_map = get_tenant_dependency_map(
        db=db,
        tenant_id=tenant_id,
    )

    # Normalize names while preserving their canonical database values.
    canonical_names = {
        name.strip().lower(): name
        for name in dependency_map["services"]
    }

    unknown_services = [
        service
        for service in normalized_services
        if service not in canonical_names
    ]

    if unknown_services:
        return {
            "status": "invalid_scenario",
            "unknown_services": unknown_services,
        }

    canonical_failed_services = [
        canonical_names[service]
        for service in normalized_services
    ]

    affected_services = set(canonical_failed_services)
    recovery_sequence = []
    impact_details = []

    for service in canonical_failed_services:
        recovery_sequence.append({
            "service": service,
            "recovery_depth": 0,
            "reason": "Original failure point",
        })

        impact = analyze_tenant_service_impact(
            db=db,
            tenant_id=tenant_id,
            service_name=service,
        )

        if impact is None:
            continue

        for item in impact["impacted_services"]:
            affected_service = item["service"]
            affected_services.add(affected_service)

            impact_details.append({
                "failed_service": service,
                "affected_service": affected_service,
                "dependency_depth": item["dependency_depth"],
                "impact_level": item["impact_level"],
            })

            recovery_sequence.append({
                "service": affected_service,
                "recovery_depth": item["dependency_depth"],
                "reason": f"Depends on failed service: {service}",
            })

    # Keep each service once, using its shortest recovery depth.
    unique_sequence = {}

    for item in recovery_sequence:
        service = item["service"]

        if service not in unique_sequence:
            unique_sequence[service] = item
        elif (
            item["recovery_depth"]
            < unique_sequence[service]["recovery_depth"]
        ):
            unique_sequence[service] = item

    ordered_sequence = sorted(
        unique_sequence.values(),
        key=lambda item: (
            item["recovery_depth"],
            item["service"].lower(),
        ),
    )

    for index, item in enumerate(ordered_sequence, start=1):
        item["step"] = index

    return {
        "scenario": "multi_service_failure",
        "failed_services": canonical_failed_services,
        "affected_services": sorted(
            affected_services,
            key=str.lower,
        ),
        "affected_count": len(affected_services),
        "impact_details": impact_details,
        "recovery_sequence": ordered_sequence,
        "total_recovery_steps": len(ordered_sequence),
        "status": "simulation_completed",
        "execution_mode": "simulation_only",
        "analysis_basis": "tenant_database_dependency_map",
    }
