
# RecoverAI - Tenant-Aware Multi-Service and Multi-Region
# Disaster Simulation Engine

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.models import Region, Service
from app.services.service_dependency_engine import (
    get_tenant_dependency_map,
    analyze_tenant_service_impact,
    build_dependency_safe_recovery_order,
)
from app.services.recovery_planner import (
    TARGET_PRESSURE_METHOD,
    calculate_target_pressure,
    get_target_pressure_level,
)


def _clamp(
    value: float,
    minimum: float = 0,
    maximum: float = 100,
) -> float:
    return max(minimum, min(maximum, value))


def _urgency_score(minutes) -> float:
    """
    Advisory urgency score.

    Shorter configured recovery objectives receive a higher score.
    This is a relative prioritization indicator, not a recovery-time
    prediction or proof that an objective can be achieved.
    """
    if minutes is None:
        return 0.0

    try:
        value = max(0.0, float(minutes))
    except (TypeError, ValueError):
        return 0.0

    return round(100 / (1 + value / 60), 2)


def _service_target_pressure(service: Service) -> dict:
    """
    Calculate configured RTO/RPO target pressure for one service.

    Target pressure is an advisory urgency indicator based on
    configured objectives. It is not measured recovery performance.
    """

    rto_urgency = _urgency_score(service.rto_minutes)
    rpo_urgency = _urgency_score(service.rpo_minutes)

    score = calculate_target_pressure(
        rto_urgency,
        rpo_urgency,
    )

    score = round(
        _clamp(float(score)),
        2,
    )

    return {
        "target_pressure_score": score,
        "target_pressure_level": get_target_pressure_level(score),
        "target_pressure_method": TARGET_PRESSURE_METHOD,
        "rto_urgency": rto_urgency,
        "rpo_urgency": rpo_urgency,
    }


def _service_priority(service: Service) -> dict:
    """
    Calculate an advisory service priority score.

    Dependency-safe ordering remains authoritative. This score is
    intended to distinguish services that are otherwise ready
    for recovery.
    """

    criticality = _clamp(
        float(service.criticality_score or 0)
    )

    rto_urgency = _urgency_score(service.rto_minutes)
    rpo_urgency = _urgency_score(service.rpo_minutes)

    score = (
        criticality * 0.50
        + rto_urgency * 0.30
        + rpo_urgency * 0.20
    )

    return {
        "criticality_score": round(criticality, 2),
        "rto_minutes": service.rto_minutes,
        "rpo_minutes": service.rpo_minutes,
        "rto_urgency_score": rto_urgency,
        "rpo_urgency_score": rpo_urgency,
        "priority_score": round(score, 2),
        "priority_method": (
            "50% criticality, 30% RTO urgency, "
            "20% RPO urgency"
        ),
    }


def _service_assessment(service: Service) -> dict:
    """
    Combine service priority and target-pressure information.
    """

    return {
        **_service_priority(service),
        **_service_target_pressure(service),
    }


def _region_context(
    service: Service,
    region_by_id: dict,
):
    region = region_by_id.get(service.region_id)

    if region is None:
        return None

    return {
        "id": str(region.id),
        "name": region.name,
        "code": region.code,
        "cloud_provider": region.cloud_provider,
        "location": region.location,
        "status": region.status,
        "recovery_mode": region.recovery_mode,
    }


def _load_tenant_inventory(
    db: Session,
    tenant_id: str,
):
    services = db.execute(
        select(Service).where(
            Service.tenant_id == tenant_id
        )
    ).scalars().all()

    regions = db.execute(
        select(Region).where(
            Region.tenant_id == tenant_id
        )
    ).scalars().all()

    service_by_name = {
        service.name.strip().lower(): service
        for service in services
    }

    region_by_id = {
        region.id: region
        for region in regions
    }

    return services, regions, service_by_name, region_by_id


def _build_priority_map(
    services: list[Service],
) -> dict[str, float]:
    """
    Build the advisory priority map used only to break ties
    between services that are already eligible for recovery.

    Dependency constraints must remain authoritative.
    """

    return {
        service.name: _service_priority(service)["priority_score"]
        for service in services
    }


def _build_aggregated_impact(
    impact_details: list[dict],
    failed_name_set: set[str],
    service_by_name: dict,
    region_by_id: dict,
):
    """
    Aggregate repeated impact paths into one record per service.

    A service can be affected by multiple failed services. The
    aggregated record preserves all known sources and the minimum
    dependency depth observed.
    """

    aggregated = {}

    for item in impact_details:
        service_name = item["affected_service"]
        key = service_name.strip().lower()

        record = aggregated.setdefault(
            key,
            {
                "service": service_name,
                "impact_sources": [],
                "dependency_depth": item["dependency_depth"],
                "impact_levels": [],
            },
        )

        source = item["failed_service"]

        if source not in record["impact_sources"]:
            record["impact_sources"].append(source)

        record["dependency_depth"] = min(
            record["dependency_depth"],
            item["dependency_depth"],
        )

        level = item.get("impact_level")

        if level and level not in record["impact_levels"]:
            record["impact_levels"].append(level)

    results = []

    for key, record in aggregated.items():
        service = service_by_name.get(key)

        assessment = (
            _service_assessment(service)
            if service is not None
            else None
        )

        results.append({
            **record,
            "is_failed_service": key in failed_name_set,
            "region": (
                _region_context(service, region_by_id)
                if service is not None
                else None
            ),
            "priority": (
                _service_priority(service)
                if service is not None
                else None
            ),
            "target_pressure": (
                _service_target_pressure(service)
                if service is not None
                else None
            ),
            "service_assessment": assessment,
        })

    results.sort(
        key=lambda item: (
            item["is_failed_service"],
            (
                item["priority"]["priority_score"]
                if item["priority"]
                else 0
            ),
        ),
        reverse=True,
    )

    return results


def _enrich_recovery_sequence(
    ordered_services: list[str],
    recovery_depth_by_service: dict,
    failed_name_set: set[str],
    service_by_name: dict,
    region_by_id: dict,
):
    """
    Enrich dependency-safe recovery steps with service assessments.

    The ordering is produced by the dependency engine. This function
    only adds explanatory and advisory metadata.
    """

    sequence = []

    for index, service_name in enumerate(
        ordered_services,
        start=1,
    ):
        service = service_by_name.get(
            service_name.strip().lower()
        )

        is_failed = (
            service_name.strip().lower()
            in failed_name_set
        )

        sequence_item = {
            "service": service_name,
            "recovery_depth": recovery_depth_by_service.get(
                service_name,
                0,
            ),
            "reason": (
                "Original failure point"
                if is_failed
                else (
                    "Affected service; recover after its "
                    "required upstream dependencies"
                )
            ),
            "step": index,
            "is_original_failure": is_failed,
        }

        if service is not None:
            assessment = _service_assessment(service)

            sequence_item.update({
                "region": _region_context(
                    service,
                    region_by_id,
                ),
                "priority": _service_priority(service),
                "target_pressure_score": (
                    assessment["target_pressure_score"]
                ),
                "target_pressure_level": (
                    assessment["target_pressure_level"]
                ),
                "target_pressure_method": (
                    assessment["target_pressure_method"]
                ),
                "rto_minutes": assessment["rto_minutes"],
                "rpo_minutes": assessment["rpo_minutes"],
                "rto_urgency": assessment["rto_urgency"],
                "rpo_urgency": assessment["rpo_urgency"],
            })
        else:
            sequence_item.update({
                "region": None,
                "priority": None,
                "target_pressure_score": None,
                "target_pressure_level": None,
                "target_pressure_method": TARGET_PRESSURE_METHOD,
                "rto_minutes": None,
                "rpo_minutes": None,
                "rto_urgency": None,
                "rpo_urgency": None,
            })

        sequence.append(sequence_item)

    return sequence


def _build_region_impact_summary(
    affected_service_details: list[dict],
    failed_region_id: str | None = None,
):
    """
    Summarize affected services by their configured region.

    When failed_region_id is provided, cross-region impact is
    calculated relative to that specific failed region.

    Without a single failed region, cross-region impact is left
    undefined rather than incorrectly counting every affected
    service as a cross-region impact.
    """

    impacted_regions = {}

    for item in affected_service_details:
        region_id = item.get("region_id")

        if region_id is None:
            continue

        if region_id not in impacted_regions:
            impacted_regions[region_id] = {
                "region_id": region_id,
                "region_name": item.get("region_name"),
                "region_code": item.get("region_code"),
                "configured_status": item.get("region_status"),
                "affected_service_count": 0,
                "affected_services": [],
                "failed_service_count": 0,
                "original_failure_count": 0,
                "downstream_affected_count": 0,
                "cross_region_affected_count": (
                    0 if failed_region_id is not None else None
                ),
            }

        summary = impacted_regions[region_id]
        summary["affected_service_count"] += 1
        summary["affected_services"].append(item["service"])

        is_original_failure = bool(
            item.get("is_original_failure")
        )

        if is_original_failure:
            summary["failed_service_count"] += 1
            summary["original_failure_count"] += 1
        else:
            summary["downstream_affected_count"] += 1

        if (
            failed_region_id is not None
            and region_id != failed_region_id
            and not is_original_failure
        ):
            summary["cross_region_affected_count"] += 1

    region_list = list(impacted_regions.values())

    region_list.sort(
        key=lambda item: (
            item["affected_service_count"],
            item["failed_service_count"],
        ),
        reverse=True,
    )

    return region_list


def _build_generic_region_summary(
    affected_service_details: list[dict],
    impacted_regions: list[dict],
):
    """
    Summarize regional distribution for a general service-failure
    scenario. No single failed region is assumed.
    """

    assigned_services = [
        item
        for item in affected_service_details
        if item.get("region_id") is not None
    ]

    unassigned_services = [
        item
        for item in affected_service_details
        if item.get("region_id") is None
    ]

    original_failures = [
        item
        for item in affected_service_details
        if item.get("is_original_failure")
    ]

    return {
        "total_affected_service_count": len(
            affected_service_details
        ),
        "assigned_affected_service_count": len(
            assigned_services
        ),
        "unassigned_affected_service_count": len(
            unassigned_services
        ),
        "original_failure_service_count": len(
            original_failures
        ),
        "downstream_affected_service_count": (
            len(affected_service_details)
            - len(original_failures)
        ),
        "impacted_region_count": len(impacted_regions),
        "cross_region_affected_count": None,
        "cross_region_count_applicable": False,
    }


def simulate_disaster(
    db: Session,
    tenant_id: str,
    failed_services: list[str],
):
    """
    Simulate a multi-service failure using tenant-scoped
    service dependency records.

    Provides:
    - Combined impact aggregation across multiple failure sources.
    - Dependency-safe recovery ordering.
    - Service criticality and RTO/RPO-based priority indicators.
    - Per-service RTO/RPO target-pressure assessments.
    - Configured region context for affected services.
    - Regional distribution summary.
    - Cycle detection and blocked recovery reporting.

    This function does not execute failover or modify infrastructure.
    """

    normalized_services = list(
        dict.fromkeys(
            service.strip().lower()
            for service in failed_services
            if isinstance(service, str) and service.strip()
        )
    )

    if not normalized_services:
        return {
            "status": "invalid_scenario",
            "reason": "no_failed_services",
            "message": "At least one failed service is required.",
        }

    dependency_map = get_tenant_dependency_map(
        db=db,
        tenant_id=tenant_id,
    )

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
            "message": (
                "One or more requested services do not exist "
                "in this tenant's service inventory."
            ),
        }

    canonical_failed_services = [
        canonical_names[service]
        for service in normalized_services
    ]

    failed_name_set = {
        service.strip().lower()
        for service in canonical_failed_services
    }

    (
        all_services,
        regions,
        service_by_name,
        region_by_id,
    ) = _load_tenant_inventory(
        db=db,
        tenant_id=tenant_id,
    )

    affected_services = set(canonical_failed_services)

    recovery_depth_by_service = {
        service: 0
        for service in canonical_failed_services
    }

    impact_details = []

    for failed_service in canonical_failed_services:
        impact = analyze_tenant_service_impact(
            db=db,
            tenant_id=tenant_id,
            service_name=failed_service,
        )

        if impact is None:
            continue

        for item in impact.get("impacted_services", []):
            affected_service = item["service"]
            depth = item["dependency_depth"]

            affected_services.add(affected_service)

            current_depth = recovery_depth_by_service.get(
                affected_service
            )

            if (
                current_depth is None
                or (
                    affected_service.strip().lower()
                    not in failed_name_set
                    and depth < current_depth
                )
            ):
                recovery_depth_by_service[affected_service] = depth

            impact_details.append({
                "failed_service": failed_service,
                "affected_service": affected_service,
                "dependency_depth": depth,
                "impact_level": item.get("impact_level"),
            })

    for service in affected_services:
        recovery_depth_by_service.setdefault(service, 0)

    aggregated_impact = _build_aggregated_impact(
        impact_details=impact_details,
        failed_name_set=failed_name_set,
        service_by_name=service_by_name,
        region_by_id=region_by_id,
    )

    affected_service_names = sorted(
        affected_services,
        key=str.lower,
    )

    affected_service_details = []

    for service_name in affected_service_names:
        service = service_by_name.get(
            service_name.strip().lower()
        )

        if service is None:
            continue

        region = _region_context(service, region_by_id)
        assessment = _service_assessment(service)

        affected_service_details.append({
            "service": service.name,
            "service_name": service.name,
            "region": region,
            "region_id": (
                region["id"] if region else None
            ),
            "region_name": (
                region["name"] if region else None
            ),
            "region_code": (
                region["code"] if region else None
            ),
            "region_status": (
                region["status"] if region else None
            ),
            "priority": _service_priority(service),
            "is_original_failure": (
                service.name.strip().lower()
                in failed_name_set
            ),
            "target_pressure_score": (
                assessment["target_pressure_score"]
            ),
            "target_pressure_level": (
                assessment["target_pressure_level"]
            ),
            "target_pressure_method": (
                assessment["target_pressure_method"]
            ),
            "rto_minutes": assessment["rto_minutes"],
            "rpo_minutes": assessment["rpo_minutes"],
            "rto_urgency": assessment["rto_urgency"],
            "rpo_urgency": assessment["rpo_urgency"],
        })

    region_impact = _build_region_impact_summary(
        affected_service_details
    )

    generic_region_summary = _build_generic_region_summary(
        affected_service_details=affected_service_details,
        impacted_regions=region_impact,
    )

    priority_by_service = _build_priority_map(
        all_services
    )

    ordering_result = build_dependency_safe_recovery_order(
        dependency_map=dependency_map,
        services_to_recover=affected_service_names,
        priority_by_service=priority_by_service,
    )

    common_result = {
        "scenario": "multi_service_failure",
        "failed_services": canonical_failed_services,
        "affected_services": affected_service_names,
        "affected_count": len(affected_services),
        "impact_details": impact_details,
        "aggregated_impact": aggregated_impact,
        "affected_service_details": affected_service_details,
        "impacted_regions": region_impact,
        "impacted_region_count": len(region_impact),
        "region_impact_summary": generic_region_summary,
        "region_count_in_tenant_inventory": len(regions),
        "service_count_in_tenant_inventory": len(all_services),
        "execution_mode": "simulation_only",
        "infrastructure_modified": False,
        "failover_executed": False,
        "recovery_executed": False,
        "analysis_basis": (
            "tenant_database_dependency_map_and_service_inventory"
        ),
        "priority_method": (
            "Advisory score: 50% criticality, "
            "30% RTO urgency, 20% RPO urgency. "
            "Dependency constraints take precedence."
        ),
        "target_pressure_method": TARGET_PRESSURE_METHOD,
        "target_pressure_basis": "configured_rto_rpo_objectives",
        "target_pressure_is_measured_performance": False,
        "priority_is_execution_authority": False,
    }

    if ordering_result["cycle_detected"]:
        return {
            **common_result,
            "recovery_sequence": [],
            "total_recovery_steps": 0,
            "status": "simulation_blocked",
            "cycle_detected": True,
            "blocked_services": ordering_result["blocked_services"],
            "message": (
                "A dependency cycle prevents a safe recovery sequence. "
                "Review the tenant service dependency configuration."
            ),
        }

    ordered_sequence = _enrich_recovery_sequence(
        ordered_services=ordering_result["ordered_services"],
        recovery_depth_by_service=recovery_depth_by_service,
        failed_name_set=failed_name_set,
        service_by_name=service_by_name,
        region_by_id=region_by_id,
    )

    return {
        **common_result,
        "recovery_sequence": ordered_sequence,
        "total_recovery_steps": len(ordered_sequence),
        "status": "simulation_completed",
        "cycle_detected": False,
        "ordering_method": (
            "Dependency-safe topological ordering; "
            "priority indicators break ties between eligible services"
        ),
        "message": (
            "Combined service impact, target-pressure assessments, "
            "and dependency-safe recovery sequence calculated "
            "from tenant inventory."
        ),
    }


def simulate_region_outage(
    db: Session,
    tenant_id: str,
    region_id: UUID,
):
    """
    Simulate an outage of a tenant-owned region.

    Reports:
    - Services assigned to the failed region.
    - Downstream services affected through dependencies.
    - Cross-region affected services.
    - Unassigned affected services.
    - Regional impact concentration.
    - Service criticality and RTO/RPO priority indicators.
    - Per-service RTO/RPO target-pressure assessments.

    Does not prove that another region can accept traffic or capacity.
    Does not execute failover or modify infrastructure.
    """

    region = db.execute(
        select(Region).where(
            Region.id == region_id,
            Region.tenant_id == tenant_id,
        )
    ).scalar_one_or_none()

    if region is None:
        return None

    regional_services = db.execute(
        select(Service)
        .where(
            Service.tenant_id == tenant_id,
            Service.region_id == region.id,
        )
        .order_by(Service.name)
    ).scalars().all()

    if not regional_services:
        return {
            "status": "invalid_scenario",
            "reason": "region_has_no_assigned_services",
            "region_id": str(region.id),
            "region_name": region.name,
            "message": (
                "No tenant services are assigned to this region. "
                "Assign services before simulating a regional outage."
            ),
        }

    failed_service_names = [
        service.name
        for service in regional_services
    ]

    result = simulate_disaster(
        db=db,
        tenant_id=tenant_id,
        failed_services=failed_service_names,
    )

    if result is None:
        return {
            "status": "invalid_scenario",
            "reason": "no_failed_services",
            "region_id": str(region.id),
        }

    if result.get("status") == "invalid_scenario":
        result.update({
            "scenario": "regional_outage",
            "region_id": str(region.id),
            "region_name": region.name,
        })
        return result

    (
        all_services,
        all_regions,
        service_by_name,
        region_by_id,
    ) = _load_tenant_inventory(
        db=db,
        tenant_id=tenant_id,
    )

    failed_name_set = {
        name.strip().lower()
        for name in failed_service_names
    }

    affected_service_details = []

    for service_name in result.get("affected_services", []):
        service = service_by_name.get(
            service_name.strip().lower()
        )

        if service is None:
            continue

        assigned_region = region_by_id.get(service.region_id)

        region_context = (
            _region_context(service, region_by_id)
            if assigned_region
            else None
        )

        is_in_failed_region = service.region_id == region.id
        assessment = _service_assessment(service)

        affected_service_details.append({
            "service": service.name,
            "service_name": service.name,
            "region": region_context,
            "region_id": (
                str(assigned_region.id)
                if assigned_region
                else None
            ),
            "region_name": (
                assigned_region.name
                if assigned_region
                else None
            ),
            "region_code": (
                assigned_region.code
                if assigned_region
                else None
            ),
            "region_status": (
                assigned_region.status
                if assigned_region
                else None
            ),
            "is_in_failed_region": is_in_failed_region,
            "assignment_status": (
                "assigned"
                if assigned_region
                else "unassigned"
            ),
            "is_original_failure": (
                service.name.strip().lower()
                in failed_name_set
            ),
            "priority": _service_priority(service),
            "target_pressure_score": (
                assessment["target_pressure_score"]
            ),
            "target_pressure_level": (
                assessment["target_pressure_level"]
            ),
            "target_pressure_method": (
                assessment["target_pressure_method"]
            ),
            "rto_minutes": assessment["rto_minutes"],
            "rpo_minutes": assessment["rpo_minutes"],
            "rto_urgency": assessment["rto_urgency"],
            "rpo_urgency": assessment["rpo_urgency"],
        })

    failed_region_services = [
        item
        for item in affected_service_details
        if item["is_in_failed_region"]
    ]

    cross_region_services = [
        item
        for item in affected_service_details
        if (
            item["region_id"] is not None
            and not item["is_in_failed_region"]
            and not item["is_original_failure"]
        )
    ]

    unassigned_services = [
        item["service"]
        for item in affected_service_details
        if item["assignment_status"] == "unassigned"
    ]

    impacted_region_list = _build_region_impact_summary(
        affected_service_details,
        failed_region_id=str(region.id),
    )

    region_impact_summary = {
        "failed_region_service_count": len(failed_region_services),
        "cross_region_affected_count": len(cross_region_services),
        "unassigned_affected_service_count": len(unassigned_services),
        "assigned_affected_service_count": (
            len(failed_region_services)
            + len(cross_region_services)
        ),
        "total_affected_service_count": len(
            affected_service_details
        ),
        "impacted_region_count": len(impacted_region_list),
        "cross_region_count_applicable": True,
    }

    enriched_sequence = []

    for step in result.get("recovery_sequence", []):
        service = service_by_name.get(
            step["service"].strip().lower()
        )

        if service is None:
            enriched_sequence.append(step)
            continue

        assessment = _service_assessment(service)

        enriched_sequence.append({
            **step,
            "region": _region_context(
                service,
                region_by_id,
            ),
            "priority": _service_priority(service),
            "target_pressure_score": (
                assessment["target_pressure_score"]
            ),
            "target_pressure_level": (
                assessment["target_pressure_level"]
            ),
            "target_pressure_method": (
                assessment["target_pressure_method"]
            ),
            "rto_minutes": assessment["rto_minutes"],
            "rpo_minutes": assessment["rpo_minutes"],
            "rto_urgency": assessment["rto_urgency"],
            "rpo_urgency": assessment["rpo_urgency"],
        })

    result.update({
        "scenario": "regional_outage",
        "region_id": str(region.id),
        "region_name": region.name,
        "failed_region": {
            "id": str(region.id),
            "name": region.name,
            "code": region.code,
            "cloud_provider": region.cloud_provider,
            "location": region.location,
            "configured_status": region.status,
            "recovery_mode": region.recovery_mode,
        },
        "region_service_count": len(regional_services),
        "regional_failed_services": failed_service_names,
        "affected_service_details": affected_service_details,
        "recovery_sequence": enriched_sequence,
        "cross_region_affected_services": [
            item["service"]
            for item in cross_region_services
        ],
        "cross_region_affected_count": len(cross_region_services),
        "unassigned_affected_services": unassigned_services,
        "impacted_regions": impacted_region_list,
        "impacted_region_count": len(impacted_region_list),
        "region_impact_summary": region_impact_summary,
        "tenant_region_count": len(all_regions),
        "tenant_service_count": len(all_services),
        "analysis_basis": (
            "tenant_region_assignment_and_database_dependency_map"
        ),
        "target_pressure_method": TARGET_PRESSURE_METHOD,
        "target_pressure_basis": "configured_rto_rpo_objectives",
        "target_pressure_is_measured_performance": False,
        "execution_mode": "simulation_only",
        "infrastructure_modified": False,
        "failover_executed": False,
        "recovery_executed": False,
        "alternate_region_capacity_verified": False,
        "replication_health_verified": False,
        "priority_is_execution_authority": False,
    })

    if result.get("status") == "simulation_blocked":
        result["message"] = (
            "Regional impact was analyzed, but a dependency cycle "
            "prevents a safe recovery sequence. Correct the dependency "
            "configuration before relying on a recovery order."
        )
    else:
        result["message"] = (
            "Regional outage impact and configured RTO/RPO target "
            "pressure were analyzed using tenant service assignments "
            "and dependency records. Cross-region affected services "
            "and advisory priorities are identified, but alternate "
            "capacity, replication health, and actual failover "
            "capability have not been verified."
        )

    return result
