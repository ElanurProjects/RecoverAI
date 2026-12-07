
# RecoverAI - Tenant-Aware Incident Recovery Report Generator

import math
from datetime import datetime, timezone
from uuid import uuid4

from app.services.incident_service import get_incident
from app.services.risk_engine import assess_risk
from app.services.recovery_planner import (
    create_recovery_plan,
    TARGET_PRESSURE_METHOD,
)


REGIONAL_PRIORITY_METHOD = (
    "Heuristic regional priority scoring based on configured "
    "service risk density, critical exposure, region status "
    "and recovery mode."
)


def _is_number(value) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _get_region_context(item: dict) -> dict | None:
    region = item.get("region")

    if isinstance(region, dict) and region:
        context = dict(region)
    else:
        region_id = item.get("region_id")

        if not region_id:
            return None

        context = {
            "id": region_id,
            "name": item.get("region_name"),
            "code": item.get("region_code"),
            "status": item.get("region_status"),
            "recovery_mode": item.get("region_recovery_mode"),
        }

    # Regional priority may be attached to the service assessment
    # rather than nested inside the region object.
    field_mapping = {
        "region_priority_score": "region_priority_score",
        "region_priority_level": "region_priority_level",
        "region_priority_rank": "region_priority_rank",
        "region_priority_components": "region_priority_components",
        "region_priority_reasons": "region_priority_reasons",
    }

    for source_field, target_field in field_mapping.items():
        if context.get(target_field) is None:
            value = item.get(source_field)

            if value is not None:
                context[target_field] = value

    return context


def _build_region_summary(
    service_assessments: list[dict],
) -> dict:
    """
    Aggregate service recovery assessments by configured region.

    Regional priority values are copied from the resilience engine
    assessments attached to the recovery plan. This function does
    not independently claim to measure regional reliability.
    """

    regions_by_id = {}
    unassigned_services = []

    for item in service_assessments:
        if not isinstance(item, dict):
            continue

        service_name = item.get("service")
        region = _get_region_context(item)

        if region is None:
            unassigned_services.append(service_name)
            continue

        region_id = (
            region.get("id")
            or region.get("code")
            or region.get("name")
        )

        if region_id is None:
            unassigned_services.append(service_name)
            continue

        region_key = str(region_id)

        if region_key not in regions_by_id:
            regions_by_id[region_key] = {
                "id": region.get("id"),
                "name": region.get("name"),
                "code": region.get("code"),
                "cloud_provider": region.get("cloud_provider"),
                "location": region.get("location"),
                "status": region.get("status"),
                "recovery_mode": region.get("recovery_mode"),
                "assigned_service_count": 0,
                "services": [],
                "critical_service_count": 0,
                "high_risk_service_count": 0,
                "highest_priority_score": 0,
                "highest_target_pressure_score": 0,
                "high_target_pressure_service_count": 0,
                "elevated_target_pressure_service_count": 0,
                "minimum_rto_minutes": None,
                "minimum_rpo_minutes": None,
                "region_priority_score": region.get(
                    "region_priority_score"
                ),
                "region_priority_level": region.get(
                    "region_priority_level"
                ),
                "region_priority_rank": region.get(
                    "region_priority_rank"
                ),
                "region_priority_components": region.get(
                    "region_priority_components"
                ) or {},
                "region_priority_reasons": region.get(
                    "region_priority_reasons"
                ) or [],
            }

        summary = regions_by_id[region_key]

        summary["assigned_service_count"] += 1

        if service_name and service_name not in summary["services"]:
            summary["services"].append(service_name)

        criticality = item.get("criticality_score")

        if _is_number(criticality) and criticality >= 80:
            summary["critical_service_count"] += 1

        service_risk = item.get("service_risk_score")

        if _is_number(service_risk) and service_risk >= 60:
            summary["high_risk_service_count"] += 1

        priority = item.get("priority_score")

        if _is_number(priority):
            summary["highest_priority_score"] = max(
                summary["highest_priority_score"],
                priority,
            )

        target_pressure = item.get("target_pressure_score")

        if _is_number(target_pressure):
            summary["highest_target_pressure_score"] = max(
                summary["highest_target_pressure_score"],
                target_pressure,
            )

        pressure_level = item.get("target_pressure_level")

        if pressure_level == "high":
            summary["high_target_pressure_service_count"] += 1
        elif pressure_level == "elevated":
            summary["elevated_target_pressure_service_count"] += 1

        rto = item.get("rto_minutes")

        if _is_number(rto) and rto >= 0:
            current_rto = summary["minimum_rto_minutes"]
            summary["minimum_rto_minutes"] = (
                rto if current_rto is None else min(current_rto, rto)
            )

        rpo = item.get("rpo_minutes")

        if _is_number(rpo) and rpo >= 0:
            current_rpo = summary["minimum_rpo_minutes"]
            summary["minimum_rpo_minutes"] = (
                rpo if current_rpo is None else min(current_rpo, rpo)
            )

        # Fill missing regional priority metadata if a later
        # service assessment contains the values.
        for field in (
            "region_priority_score",
            "region_priority_level",
            "region_priority_rank",
        ):
            if summary.get(field) is None and region.get(field) is not None:
                summary[field] = region[field]

        if (
            not summary["region_priority_components"]
            and region.get("region_priority_components")
        ):
            summary["region_priority_components"] = (
                region["region_priority_components"]
            )

        if (
            not summary["region_priority_reasons"]
            and region.get("region_priority_reasons")
        ):
            summary["region_priority_reasons"] = (
                region["region_priority_reasons"]
            )

    region_list = list(regions_by_id.values())

    region_list.sort(
        key=lambda region: (
            (
                region["region_priority_score"]
                if _is_number(region["region_priority_score"])
                else -1
            ),
            region["highest_target_pressure_score"],
            region["highest_priority_score"],
            region["critical_service_count"],
            region["assigned_service_count"],
        ),
        reverse=True,
    )

    # Keep the rank consistent with the sorted list of assessed regions.
    assessed_rank = 0

    for region in region_list:
        if _is_number(region.get("region_priority_score")):
            assessed_rank += 1

            if region.get("region_priority_rank") is None:
                region["region_priority_rank"] = assessed_rank

    return {
        "region_count": len(region_list),
        "assigned_service_count": sum(
            region["assigned_service_count"]
            for region in region_list
        ),
        "unassigned_service_count": len(unassigned_services),
        "unassigned_services": unassigned_services,
        "regions": region_list,
        "capacity_verified": False,
        "failover_verified": False,
        "summary_basis": "tenant_service_region_assignments",
    }


def _build_service_assessments(plan: dict) -> list[dict]:
    assessments = plan.get("service_risk_assessments", [])

    if isinstance(assessments, list) and assessments:
        return assessments

    recovery_steps = plan.get("recovery_plan", [])

    if not isinstance(recovery_steps, list):
        return []

    fields = (
        "service",
        "incident_risk_score",
        "service_risk_score",
        "service_risk_level",
        "criticality_score",
        "rto_minutes",
        "rpo_minutes",
        "rto_urgency",
        "rpo_urgency",
        "target_pressure_score",
        "target_pressure_level",
        "target_pressure_method",
        "priority_score",
        "dependency_depth",
        "impact_level",
        "region",
        "region_id",
        "region_name",
        "region_code",
        "region_status",
        "region_recovery_mode",
        "region_assignment_status",
        "region_priority_score",
        "region_priority_level",
        "region_priority_rank",
        "region_priority_components",
        "region_priority_reasons",
    )

    return [
        {
            field: item.get(field)
            for field in fields
        }
        for item in recovery_steps
        if (
            isinstance(item, dict)
            and item.get("service_risk_score") is not None
        )
    ]


def _build_target_pressure_summary(
    service_assessments: list[dict],
) -> dict:
    """Aggregate configured RTO/RPO target pressure across services."""

    valid_assessments = [
        item
        for item in service_assessments
        if (
            isinstance(item, dict)
            and _is_number(item.get("target_pressure_score"))
        )
    ]

    if not valid_assessments:
        return {
            "assessment_count": 0,
            "average_target_pressure_score": None,
            "highest_target_pressure_score": None,
            "high_pressure_service_count": 0,
            "elevated_pressure_service_count": 0,
            "method": TARGET_PRESSURE_METHOD,
            "basis": "configured_rto_rpo_objectives",
        }

    scores = [
        item["target_pressure_score"]
        for item in valid_assessments
    ]

    return {
        "assessment_count": len(valid_assessments),
        "average_target_pressure_score": round(
            sum(scores) / len(scores)
        ),
        "highest_target_pressure_score": max(scores),
        "high_pressure_service_count": sum(
            1
            for item in valid_assessments
            if item.get("target_pressure_level") == "high"
        ),
        "elevated_pressure_service_count": sum(
            1
            for item in valid_assessments
            if item.get("target_pressure_level") == "elevated"
        ),
        "method": TARGET_PRESSURE_METHOD,
        "basis": "configured_rto_rpo_objectives",
    }


def _build_regional_priority_summary(
    region_summary: dict,
    plan: dict,
) -> dict:
    """Build the regional priority payload consumed by PDF reporting."""

    regions = region_summary.get("regions") or []

    assessed_regions = [
        region
        for region in regions
        if _is_number(region.get("region_priority_score"))
    ]

    scores = [
        region["region_priority_score"]
        for region in assessed_regions
    ]

    level_counts = {}

    for region in assessed_regions:
        level = region.get("region_priority_level") or "unclassified"
        level_counts[level] = level_counts.get(level, 0) + 1

    highest_priority_region = (
        assessed_regions[0]
        if assessed_regions
        else None
    )

    planner_assessments = plan.get(
        "regional_priority_assessments"
    )

    if not isinstance(planner_assessments, list):
        planner_assessments = []

    # Prefer the full resilience-engine assessments if the planner
    # supplies them. Otherwise use the region aggregates built above.
    priority_assessments = (
        planner_assessments
        if planner_assessments
        else assessed_regions
    )

    average_score = (
        round(sum(scores) / len(scores))
        if scores
        else None
    )

    return {
        "assessment_count": len(assessed_regions),
        "average_region_priority_score": average_score,
        "highest_region_priority_score": (
            max(scores) if scores else None
        ),
        "highest_priority_region": highest_priority_region,
        "priority_level_counts": level_counts,
        "regional_priority_assessments": priority_assessments,
        "method": plan.get(
            "regional_priority_method",
            REGIONAL_PRIORITY_METHOD,
        ),
        "available": bool(
            plan.get(
                "regional_priority_available",
                bool(assessed_regions),
            )
        ),
        "basis": "configured_region_and_service_inventory",
        "operational_readiness_verified": False,
    }


def _build_recovery_ordering(plan: dict) -> dict:
    cycle_detected = bool(
        plan.get("cycle_detected", False)
    )

    blocked_services = plan.get("blocked_services", [])

    if not isinstance(blocked_services, list):
        blocked_services = []

    return {
        "method": plan.get(
            "ordering_method",
            "dependency_safe_topological_order",
        ),
        "cycle_detected": cycle_detected,
        "blocked_services": blocked_services,
        "status": (
            "recovery_order_blocked"
            if cycle_detected
            else "dependency_safe"
        ),
        "priority_is_advisory": True,
    }


def generate_incident_recovery_report(
    db,
    tenant_id: str,
    incident_id,
    failed_service: str,
):
    incident = get_incident(
        db,
        incident_id,
        tenant_id,
    )

    if incident is None:
        return None

    risk = assess_risk(incident)

    plan = create_recovery_plan(
        db=db,
        tenant_id=tenant_id,
        failed_service=failed_service,
        risk_score=risk["risk_score"],
    )

    if plan is None:
        return None

    affected_services = incident.affected_services or []

    service_risk_assessments = _build_service_assessments(
        plan
    )

    region_summary = _build_region_summary(
        service_risk_assessments
    )

    regional_priority_summary = _build_regional_priority_summary(
        region_summary,
        plan,
    )

    target_pressure_summary = _build_target_pressure_summary(
        service_risk_assessments
    )

    recovery_ordering = _build_recovery_ordering(plan)

    scope_and_limitations = [
        (
            "This report is generated from the tenant-scoped "
            "RecoverAI incident and service inventory."
        ),
        (
            "Risk scores and recovery priorities are calculated "
            "using prototype rules and configured values."
        ),
        (
            "Service risk scores are heuristic estimates, "
            "not measured failure probabilities."
        ),
        (
            "Regional priority scores are heuristic indicators "
            "derived from configured service exposure, region status "
            "and recovery mode."
        ),
        (
            "Target pressure scores are derived from configured "
            "RTO and RPO objectives, not observed recovery performance."
        ),
        (
            "Region assignments and region status values are "
            "manually configured tenant metadata, not live "
            "infrastructure telemetry."
        ),
        (
            "No live infrastructure, cloud platform, backup system, "
            "or external monitoring platform was inspected."
        ),
        (
            "Cross-region recovery capacity, replication health, "
            "and actual failover readiness were not verified."
        ),
        (
            "The dependency-safe recovery order uses the configured "
            "tenant service dependency map."
        ),
        (
            "Priority scores help order services when dependency "
            "constraints permit; they do not override dependencies."
        ),
        (
            "RTO and RPO values are configured objectives, "
            "not measured recovery or data-loss results."
        ),
        (
            "If a dependency cycle is detected, recovery ordering "
            "is blocked while service risk assessments remain available."
        ),
        (
            "The recovery plan is advisory and does not execute "
            "infrastructure changes."
        ),
        (
            "Authorized engineers must validate recommendations "
            "before operational use."
        ),
    ]

    return {
        "report_title": "RecoverAI Incident Recovery Report",
        "report_id": f"RAR-{uuid4().hex[:12].upper()}",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "tenant_id": tenant_id,

        "incident": {
            "id": str(incident.id),
            "title": incident.title,
            "description": incident.description,
            "severity": incident.severity,
            "status": incident.status,
            "affected_services": affected_services,
            "rto_minutes": incident.rto_minutes,
            "rpo_minutes": incident.rpo_minutes,
            "created_at": (
                incident.created_at.isoformat()
                if incident.created_at
                else None
            ),
        },

        "risk_assessment": risk,

        "service_risk_assessments": service_risk_assessments,
        "service_risk_assessment_count": len(
            service_risk_assessments
        ),

        "target_pressure_summary": target_pressure_summary,
        "target_pressure_method": TARGET_PRESSURE_METHOD,

        "region_summary": region_summary,
        "regional_priority_summary": regional_priority_summary,
        "regional_priority_method": regional_priority_summary["method"],

        "recovery_plan": plan,
        "recovery_ordering": recovery_ordering,

        "risk_method": plan.get("risk_method"),
        "priority_method": plan.get("priority_method"),
        "ordering_method": plan.get("ordering_method"),

        "scope_and_limitations": scope_and_limitations,

        "status": (
            "recovery_order_blocked"
            if recovery_ordering["cycle_detected"]
            else "report_generated"
        ),
        "execution_mode": "recommendation_only",
        "infrastructure_modified": False,
        "failover_executed": False,
        "recovery_executed": False,
    }
