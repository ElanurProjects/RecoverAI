
from collections import defaultdict, deque

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.models import Region, Service, ServiceDependency


ARCHITECTURE_METHOD = "tenant_regional_topology_v2"

RECOVERY_MODE_DESCRIPTIONS = {
    "active-active": (
        "Configured as active-active; replica health, traffic "
        "distribution, and cross-region synchronization are unverified."
    ),
    "active-passive": (
        "Configured as active-passive; standby readiness, replication, "
        "and promotion procedures are unverified."
    ),
    "pilot-light": (
        "Configured as pilot-light; activation readiness and recovery "
        "duration are unverified."
    ),
    "backup-restore": (
        "Configured as backup-restore; backup integrity and restore "
        "readiness are unverified."
    ),
}

SUPPORTED_RECOVERY_MODES = set(RECOVERY_MODE_DESCRIPTIONS)


def _safe_int(value, default=0):
    try:
        return int(value) if value is not None else default
    except (TypeError, ValueError):
        return default


def _service_record(service, region_by_id):
    region = region_by_id.get(service.region_id)

    return {
        "id": str(service.id),
        "name": service.name,
        "status": service.status,
        "criticality_score": _safe_int(
            service.criticality_score
        ),
        "rto_minutes": service.rto_minutes,
        "rpo_minutes": service.rpo_minutes,
        "region_id": str(region.id) if region else None,
        "region_name": region.name if region else None,
        "region_code": region.code if region else None,
        "region_assignment_status": (
            "assigned" if region else "unassigned"
        ),
    }


def _region_identity(region):
    return {
        "region_id": str(region.id),
        "region_name": region.name,
        "region_code": region.code,
    }


def _build_dependency_graph(services, dependencies):
    """
    Build a tenant-scoped directed graph.

    Edge direction:
        dependency -> dependent service
    """

    service_by_id = {
        service.id: service
        for service in services
    }

    adjacency = {
        service.id: set()
        for service in services
    }

    dependency_fanout = defaultdict(set)
    dependency_edges = []
    cross_region_edges = []

    for dependency in dependencies:
        source = service_by_id.get(
            dependency.dependency_service_id
        )
        target = service_by_id.get(
            dependency.dependent_service_id
        )

        if source is None or target is None:
            continue

        adjacency[source.id].add(target.id)
        dependency_fanout[source.id].add(target.id)

        source_region = source.region_id
        target_region = target.region_id

        is_cross_region = (
            source_region is not None
            and target_region is not None
            and source_region != target_region
        )

        edge = {
            "dependency_service_id": str(source.id),
            "dependency_service": source.name,
            "dependent_service_id": str(target.id),
            "dependent_service": target.name,
            "dependency_region_id": (
                str(source_region) if source_region else None
            ),
            "dependent_region_id": (
                str(target_region) if target_region else None
            ),
            "cross_region": is_cross_region,
        }

        dependency_edges.append(edge)

        if is_cross_region:
            cross_region_edges.append(edge)

    return (
        service_by_id,
        adjacency,
        dependency_fanout,
        dependency_edges,
        cross_region_edges,
    )


def _detect_dependency_cycles(services, adjacency):
    """
    Detect whether the configured service dependency graph
    contains cycles using Kahn's topological algorithm.

    This identifies cyclic topology, not runtime deadlocks.
    """

    in_degree = {
        service.id: 0
        for service in services
    }

    for source_id, targets in adjacency.items():
        for target_id in targets:
            in_degree[target_id] += 1

    queue = deque(
        service_id
        for service_id, degree in in_degree.items()
        if degree == 0
    )

    processed = 0

    while queue:
        current_id = queue.popleft()
        processed += 1

        for target_id in adjacency.get(current_id, set()):
            in_degree[target_id] -= 1

            if in_degree[target_id] == 0:
                queue.append(target_id)

    cyclic = processed != len(services)

    return {
        "cycle_detected": cyclic,
        "acyclic_service_count": processed,
        "service_count": len(services),
        "cycle_involved_service_count": (
            len(services) - processed
        ),
        "method": "kahn_topological_cycle_detection",
        "interpretation": (
            "A cycle exists in the configured dependency graph."
            if cyclic
            else "No cycle was detected in the configured dependency graph."
        ),
        "runtime_validation": False,
    }


def _collect_region_failure_impact(
    region,
    region_services,
    service_by_id,
    adjacency,
    region_by_id,
):
    """
    Estimate service impact if all services assigned to a region
    become unavailable.

    Dependency direction:
        dependency -> dependent service

    This is a topology-based scenario, not a live failover test.
    """

    failed_ids = {
        service.id
        for service in region_services
    }

    visited = set(failed_ids)

    queue = deque(
        (service_id, 0)
        for service_id in sorted(failed_ids, key=str)
    )

    impacted = []

    while queue:
        current_id, depth = queue.popleft()

        for dependent_id in sorted(
            adjacency.get(current_id, []),
            key=str,
        ):
            if dependent_id in visited:
                continue

            visited.add(dependent_id)
            next_depth = depth + 1

            dependent = service_by_id[dependent_id]
            dependent_region = region_by_id.get(
                dependent.region_id
            )

            impacted.append({
                "service_id": str(dependent.id),
                "service": dependent.name,
                "dependency_depth": next_depth,
                "impact_level": (
                    "direct" if next_depth == 1 else "indirect"
                ),
                "region_id": (
                    str(dependent_region.id)
                    if dependent_region else None
                ),
                "region_name": (
                    dependent_region.name
                    if dependent_region else None
                ),
                "cross_region_impact": (
                    dependent.region_id != region.id
                ),
            })

            queue.append((dependent_id, next_depth))

    affected_region_ids = {
        item["region_id"]
        for item in impacted
        if item["region_id"] is not None
    }

    cross_region_count = sum(
        1
        for item in impacted
        if item["cross_region_impact"]
    )

    return {
        **_region_identity(region),
        "failed_service_count": len(failed_ids),
        "impacted_service_count": len(impacted),
        "cross_region_impacted_service_count": cross_region_count,
        "affected_region_count": len(affected_region_ids),
        "impacted_services": impacted,
        "scenario_basis": (
            "configured_service_region_and_dependency_map"
        ),
        "execution_mode": "simulation_only",
        "failover_executed": False,
    }


def _build_region_topology(
    regions,
    services,
    dependency_edges,
    region_by_id,
):
    """
    Aggregate service dependencies into directed region-to-region
    relationships.

    A region edge exists when at least one configured service
    dependency crosses between two assigned regions.
    """

    topology = {}

    for region in regions:
        topology[str(region.id)] = {
            **_region_identity(region),
            "outbound_region_dependency_count": 0,
            "inbound_region_dependency_count": 0,
            "connected_regions": set(),
            "dependency_edges": [],
        }

    for edge in dependency_edges:
        if not edge["cross_region"]:
            continue

        source_id = edge["dependency_region_id"]
        target_id = edge["dependent_region_id"]

        if source_id not in topology or target_id not in topology:
            continue

        source = topology[source_id]
        target = topology[target_id]

        source["outbound_region_dependency_count"] += 1
        target["inbound_region_dependency_count"] += 1

        source["connected_regions"].add(target_id)
        target["connected_regions"].add(source_id)

        source["dependency_edges"].append(edge)

    results = []

    for region_id, item in topology.items():
        results.append({
            **item,
            "connected_regions": sorted(
                item["connected_regions"]
            ),
            "connected_region_count": len(
                item["connected_regions"]
            ),
        })

    results.sort(
        key=lambda item: (
            -item["outbound_region_dependency_count"],
            -item["inbound_region_dependency_count"],
            item["region_name"].lower(),
        )
    )

    return results


def _assess_recovery_modes(regions):
    """
    Report declared recovery modes without assuming that
    the underlying infrastructure implements them.
    """

    assessments = []

    for region in regions:
        mode = (region.recovery_mode or "").strip().lower()

        if mode not in SUPPORTED_RECOVERY_MODES:
            status = "unsupported_or_unspecified"
        else:
            status = "configured_unverified"

        assessments.append({
            **_region_identity(region),
            "recovery_mode": mode or None,
            "assessment_status": status,
            "description": RECOVERY_MODE_DESCRIPTIONS.get(
                mode,
                "No supported recovery mode is configured."
            ),
            "replication_verified": False,
            "standby_readiness_verified": False,
            "capacity_verified": False,
            "failover_test_verified": False,
        })

    return assessments


def _build_architecture_pattern_summary(regions):
    """
    Describe declared regional recovery patterns.

    The existence of a configured mode does not prove that
    a working multi-region architecture exists.
    """

    assessments = _assess_recovery_modes(regions)

    mode_counts = defaultdict(int)

    for item in assessments:
        mode_counts[
            item["recovery_mode"] or "unspecified"
        ] += 1

    active_active_count = mode_counts.get("active-active", 0)
    active_passive_count = mode_counts.get("active-passive", 0)

    if active_active_count and active_passive_count:
        declared_pattern = "mixed_active_active_and_active_passive"
    elif active_active_count:
        declared_pattern = "active_active_configured"
    elif active_passive_count:
        declared_pattern = "active_passive_configured"
    elif regions:
        declared_pattern = "non_active_recovery_modes_configured"
    else:
        declared_pattern = "no_regions_configured"

    return {
        "declared_architecture_pattern": declared_pattern,
        "region_count": len(regions),
        "recovery_mode_counts": dict(mode_counts),
        "region_assessments": assessments,
        "architecture_verified": False,
        "replication_verified": False,
        "traffic_distribution_verified": False,
        "failover_readiness_verified": False,
        "assessment_basis": (
            "tenant_configured_region_recovery_modes"
        ),
    }


def _build_critical_dependency_hubs(
    services,
    dependency_fanout,
    region_by_id,
    service_by_id,
):
    hubs = []

    for service_id, dependent_ids in dependency_fanout.items():
        if not dependent_ids:
            continue

        service = service_by_id[service_id]
        service_region = region_by_id.get(service.region_id)

        dependent_services = [
            service_by_id[item_id]
            for item_id in dependent_ids
        ]

        dependent_region_ids = {
            item.region_id
            for item in dependent_services
            if item.region_id is not None
        }

        hubs.append({
            "service_id": str(service.id),
            "service": service.name,
            "region_id": (
                str(service_region.id)
                if service_region else None
            ),
            "region_name": (
                service_region.name
                if service_region else None
            ),
            "criticality_score": _safe_int(
                service.criticality_score
            ),
            "direct_dependent_count": len(dependent_ids),
            "dependent_services": sorted(
                item.name for item in dependent_services
            ),
            "dependent_region_count": len(
                dependent_region_ids
            ),
            "potential_spof_candidate": True,
            "assessment_note": (
                "High dependency fan-out identifies a critical "
                "dependency hub. Actual single-point-of-failure "
                "status requires redundancy, replica, deployment, "
                "and runtime topology evidence."
            ),
        })

    hubs.sort(
        key=lambda item: (
            -item["direct_dependent_count"],
            -item["criticality_score"],
            item["service"].lower(),
        )
    )

    return hubs


def analyze_regional_architecture(
    db: Session,
    tenant_id: str,
) -> dict:
    """
    Build a tenant-scoped regional architecture assessment.

    Includes:
    - Region and recovery-mode inventory
    - Directed cross-region dependency topology
    - Region outage impact scenarios
    - Dependency cycle detection
    - Critical dependency hubs
    - Potential SPOF investigation candidates
    - Unassigned services
    - Declared Active-Active / Active-Passive patterns

    Does not verify replication, capacity, live health,
    backup integrity, or failover readiness.
    """

    regions = db.execute(
        select(Region)
        .where(Region.tenant_id == tenant_id)
        .order_by(Region.name)
    ).scalars().all()

    services = db.execute(
        select(Service)
        .where(Service.tenant_id == tenant_id)
        .order_by(Service.name)
    ).scalars().all()

    dependencies = db.execute(
        select(ServiceDependency)
        .where(ServiceDependency.tenant_id == tenant_id)
    ).scalars().all()

    region_by_id = {
        region.id: region
        for region in regions
    }

    services_by_region = defaultdict(list)
    unassigned_services = []

    for service in services:
        if service.region_id in region_by_id:
            services_by_region[service.region_id].append(
                service
            )
        else:
            unassigned_services.append(
                _service_record(service, region_by_id)
            )

    (
        service_by_id,
        adjacency,
        dependency_fanout,
        dependency_edges,
        cross_region_edges,
    ) = _build_dependency_graph(
        services,
        dependencies,
    )

    region_assessments = []

    for region in regions:
        assigned = services_by_region.get(region.id, [])

        mode = (region.recovery_mode or "").strip().lower()

        region_assessments.append({
            **_region_identity(region),
            "cloud_provider": region.cloud_provider,
            "location": region.location,
            "status": region.status,
            "recovery_mode": mode or None,
            "recovery_mode_description": (
                RECOVERY_MODE_DESCRIPTIONS.get(
                    mode,
                    "Recovery mode is not recognized."
                )
            ),
            "assigned_service_count": len(assigned),
            "services": [
                _service_record(service, region_by_id)
                for service in assigned
            ],
            "configuration_only": True,
        })

    region_failure_scenarios = []

    for region in regions:
        scenario = _collect_region_failure_impact(
            region=region,
            region_services=services_by_region.get(
                region.id, []
            ),
            service_by_id=service_by_id,
            adjacency=adjacency,
            region_by_id=region_by_id,
        )

        region_failure_scenarios.append(scenario)

    region_topology = _build_region_topology(
        regions=regions,
        services=services,
        dependency_edges=dependency_edges,
        region_by_id=region_by_id,
    )

    dependency_cycle_assessment = _detect_dependency_cycles(
        services,
        adjacency,
    )

    critical_dependency_hubs = _build_critical_dependency_hubs(
        services=services,
        dependency_fanout=dependency_fanout,
        region_by_id=region_by_id,
        service_by_id=service_by_id,
    )

    architecture_pattern_summary = (
        _build_architecture_pattern_summary(regions)
    )

    recovery_mode_counts = defaultdict(int)

    for region in regions:
        recovery_mode_counts[
            (region.recovery_mode or "unspecified").strip().lower()
        ] += 1

    cross_region_ratio = (
        round(
            len(cross_region_edges) / len(dependency_edges) * 100,
            2,
        )
        if dependency_edges
        else 0
    )

    return {
        "tenant_id": str(tenant_id),
        "status": "assessed",
        "architecture_method": ARCHITECTURE_METHOD,
        "region_count": len(regions),
        "service_count": len(services),
        "assigned_service_count": (
            len(services) - len(unassigned_services)
        ),
        "unassigned_service_count": len(unassigned_services),
        "dependency_count": len(dependency_edges),
        "cross_region_dependency_count": len(
            cross_region_edges
        ),
        "cross_region_dependency_ratio_percent": (
            cross_region_ratio
        ),
        "recovery_mode_counts": dict(recovery_mode_counts),
        "regions": region_assessments,
        "region_topology": region_topology,
        "dependency_edges": dependency_edges,
        "cross_region_dependencies": cross_region_edges,
        "region_failure_scenarios": region_failure_scenarios,
        "dependency_cycle_assessment": (
            dependency_cycle_assessment
        ),
        "critical_dependency_hubs": critical_dependency_hubs,
        "architecture_pattern_summary": (
            architecture_pattern_summary
        ),
        "unassigned_services": unassigned_services,
        "limitations": [
            "Assessment uses tenant-configured regions and service dependencies.",
            "Recovery modes represent configuration, not verified infrastructure behavior.",
            "Replica counts, replication lag, capacity, and live health are not measured.",
            "Cross-region dependencies do not prove that traffic or data can fail over.",
            "Dependency cycles identify configured topology concerns, not runtime deadlocks.",
            "Critical dependency hubs are candidates for further SPOF investigation, not confirmed SPOFs.",
            "No failover, failback, recovery, or infrastructure modification is executed.",
        ],
        "execution_mode": "analysis_only",
        "infrastructure_modified": False,
        "failover_executed": False,
        "recovery_executed": False,
        "failback_executed": False,
    }
