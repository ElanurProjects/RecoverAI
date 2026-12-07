
# RecoverAI - Tenant-Aware Intelligent Recovery Planning API

import math
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.auth import get_current_user
from app.domain.models import Region, Service, User
from app.services.incident_service import get_incident
from app.services.risk_engine import assess_risk
from app.services.recovery_planner import (
    create_recovery_plan,
    TARGET_PRESSURE_METHOD,
    REGIONAL_PRIORITY_METHOD,
)
from app.services.recovery_time_predictor import predict_recovery_time
from app.services.decision_recommendation_engine import generate_explainable_recommendations
from app.services.recovery_validation import validate_recovery_plan
from app.schemas.recovery_validation import RecoveryPlanValidation


router = APIRouter(
    prefix="/recovery",
    tags=["Intelligent Recovery Planning"],
)


def _is_number(value) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _assessment_from_step(step: dict) -> dict:
    """Build a complete risk and regional assessment from a step."""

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

    return {
        field: step.get(field)
        for field in fields
    }


def _region_value(step: dict, region: dict, key: str):
    """Read a region attribute from nested or flattened step data."""

    if isinstance(region, dict) and region.get(key) is not None:
        return region.get(key)

    return step.get(key)


def _build_region_summary(assessments: list) -> dict:
    """
    Aggregate service assessments by configured region.

    Supports both ordered recovery steps and complete service
    assessments returned when dependency ordering is blocked.
    """

    regions = {}
    unassigned_services = []

    for item in assessments:
        if not isinstance(item, dict):
            continue

        service_name = item.get("service")
        region = item.get("region")

        if not isinstance(region, dict):
            region = {}

        region_id = _region_value(item, region, "id")
        region_name = _region_value(item, region, "name")
        region_code = _region_value(item, region, "code")
        region_status = _region_value(item, region, "status")
        recovery_mode = _region_value(
            item,
            region,
            "recovery_mode",
        )

        region_priority_score = _region_value(
            item,
            region,
            "region_priority_score",
        )
        region_priority_level = _region_value(
            item,
            region,
            "region_priority_level",
        )
        region_priority_rank = _region_value(
            item,
            region,
            "region_priority_rank",
        )

        if not region_id:
            if service_name:
                unassigned_services.append(service_name)
            continue

        key = str(region_id)

        if key not in regions:
            regions[key] = {
                "region_id": key,
                "region_name": region_name,
                "region_code": region_code,
                "region_status": region_status,
                "recovery_mode": recovery_mode,
                "service_count": 0,
                "services": [],
                "highest_priority_score": 0,
                "highest_target_pressure_score": 0,
                "high_target_pressure_service_count": 0,
                "elevated_target_pressure_service_count": 0,
                "minimum_rto_minutes": None,
                "minimum_rpo_minutes": None,
                "region_priority_score": None,
                "region_priority_level": region_priority_level,
                "region_priority_rank": region_priority_rank,
                "region_priority_components": (
                    item.get("region_priority_components")
                    or region.get("region_priority_components")
                    or {}
                ),
                "region_priority_reasons": (
                    item.get("region_priority_reasons")
                    or region.get("region_priority_reasons")
                    or []
                ),
                "regional_priority_available": False,
            }

        summary = regions[key]
        summary["service_count"] += 1

        if service_name and service_name not in summary["services"]:
            summary["services"].append(service_name)

        priority_score = item.get("priority_score")

        if _is_number(priority_score):
            summary["highest_priority_score"] = max(
                summary["highest_priority_score"],
                priority_score,
            )

        target_pressure_score = item.get(
            "target_pressure_score"
        )

        if _is_number(target_pressure_score):
            summary["highest_target_pressure_score"] = max(
                summary["highest_target_pressure_score"],
                target_pressure_score,
            )

        if _is_number(region_priority_score):
            current_region_score = summary[
                "region_priority_score"
            ]

            if current_region_score is None:
                summary["region_priority_score"] = (
                    region_priority_score
                )
            else:
                summary["region_priority_score"] = max(
                    current_region_score,
                    region_priority_score,
                )

            summary["regional_priority_available"] = True

        if region_priority_level:
            summary["region_priority_level"] = (
                region_priority_level
            )

        if _is_number(region_priority_rank):
            current_rank = summary["region_priority_rank"]

            if not _is_number(current_rank):
                summary["region_priority_rank"] = (
                    region_priority_rank
                )
            else:
                summary["region_priority_rank"] = min(
                    current_rank,
                    region_priority_rank,
                )

        target_pressure_level = item.get(
            "target_pressure_level"
        )

        if target_pressure_level == "high":
            summary["high_target_pressure_service_count"] += 1
        elif target_pressure_level == "elevated":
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

    region_list = list(regions.values())

    region_list.sort(
        key=lambda item: (
            item["region_priority_score"]
            if item["region_priority_score"] is not None
            else -1,
            item["highest_target_pressure_score"],
            item["highest_priority_score"],
            item["service_count"],
        ),
        reverse=True,
    )

    return {
        "region_count": len(region_list),
        "regions": region_list,
        "unassigned_service_count": len(unassigned_services),
        "unassigned_services": unassigned_services,
        "regional_priority_available": any(
            item["regional_priority_available"]
            for item in region_list
        ),
        "capacity_verified": False,
        "failover_verified": False,
        "summary_basis": "tenant_service_region_assignments",
        "priority_method": REGIONAL_PRIORITY_METHOD,
    }


def _build_region_priority_summary(region_summary: dict) -> dict:
    """Create a compact regional priority overview."""

    regions = region_summary.get("regions", [])

    assessed_regions = [
        item
        for item in regions
        if (
            isinstance(item, dict)
            and _is_number(item.get("region_priority_score"))
        )
    ]

    if not assessed_regions:
        return {
            "available": False,
            "assessment_count": 0,
            "average_region_priority_score": None,
            "highest_region_priority_score": None,
            "highest_priority_region": None,
            "priority_level_counts": {},
            "regional_priority_assessments": [],
            "method": REGIONAL_PRIORITY_METHOD,
            "basis": "configured_region_and_service_inventory",
            "readiness_verified": False,
        }

    scores = [
        item["region_priority_score"]
        for item in assessed_regions
    ]

    highest_region = max(
        assessed_regions,
        key=lambda item: item["region_priority_score"],
    )

    level_counts = {}

    for item in assessed_regions:
        level = item.get("region_priority_level") or "unclassified"
        level_counts[level] = level_counts.get(level, 0) + 1

    return {
        "available": True,
        "assessment_count": len(assessed_regions),
        "average_region_priority_score": round(
            sum(scores) / len(scores)
        ),
        "highest_region_priority_score": max(scores),
        "highest_priority_region": highest_region,
        "priority_level_counts": level_counts,
        "regional_priority_assessments": assessed_regions,
        "method": REGIONAL_PRIORITY_METHOD,
        "basis": "configured_region_and_service_inventory",
        "readiness_verified": False,
    }


def _build_target_pressure_summary(
    assessments: list,
) -> dict:
    """Summarize configured RTO/RPO target pressure across services."""

    valid_assessments = [
        item
        for item in assessments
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


def enrich_recovery_plan(plan: dict) -> dict:
    """
    Normalize recovery plan output for API consumers.

    Preserves service risk, target pressure, regional priority
    and compatibility with blocked or completed recovery plans.
    """

    plan = dict(plan)

    recovery_steps = plan.get("recovery_plan", [])

    if not isinstance(recovery_steps, list):
        recovery_steps = []

    service_risk_assessments = plan.get(
        "service_risk_assessments",
        [],
    )

    if not isinstance(service_risk_assessments, list):
        service_risk_assessments = []

    service_risk_assessments = [
        item
        for item in service_risk_assessments
        if isinstance(item, dict)
    ]

    if not service_risk_assessments:
        service_risk_assessments = [
            _assessment_from_step(step)
            for step in recovery_steps
            if (
                isinstance(step, dict)
                and step.get("service_risk_score") is not None
            )
        ]

    plan["service_risk_assessments"] = service_risk_assessments
    plan["service_risk_assessment_count"] = len(
        service_risk_assessments
    )

    cycle_detected = bool(
        plan.get("cycle_detected", False)
    )

    blocked_services = plan.get("blocked_services", [])

    if not isinstance(blocked_services, list):
        blocked_services = []

    plan["recovery_time_prediction"] = predict_recovery_time(
        recovery_steps=recovery_steps,
        service_assessments=service_risk_assessments,
        cycle_detected=cycle_detected,
    )

    plan["decision_recommendations"] = generate_explainable_recommendations(
        recovery_plan=recovery_steps,
        service_assessments=service_risk_assessments,
        risk_score=plan.get("risk_score"),
        risk_level=plan.get("risk_level"),
        cycle_detected=cycle_detected,
    )
    plan["recovery_ordering"] = {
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

    plan.setdefault(
        "risk_method",
        (
            "50% incident risk + 25% service criticality "
            "+ 15% RTO urgency + 10% RPO urgency"
        ),
    )

    plan.setdefault(
        "priority_method",
        (
            "40% criticality + 25% service risk "
            "+ 20% RTO urgency + 15% RPO urgency"
        ),
    )

    plan.setdefault(
        "regional_priority_method",
        REGIONAL_PRIORITY_METHOD,
    )

    plan.setdefault(
        "target_pressure_method",
        TARGET_PRESSURE_METHOD,
    )

    plan["target_pressure_summary"] = (
        _build_target_pressure_summary(
            service_risk_assessments
        )
    )

    # Use complete service assessments when a dependency cycle
    # prevents recovery steps from being generated.
    region_source = (
        recovery_steps
        if recovery_steps
        else service_risk_assessments
    )

    plan["region_summary"] = _build_region_summary(
        region_source
    )

    plan["regional_priority_summary"] = (
        _build_region_priority_summary(
            plan["region_summary"]
        )
    )

    plan["regional_priority_available"] = (
        plan["regional_priority_summary"]["available"]
    )

    plan["regional_priority_assessment_count"] = (
        plan["regional_priority_summary"]["assessment_count"]
    )

    plan["execution_mode"] = plan.get(
        "execution_mode",
        "recommendation_only",
    )

    plan["infrastructure_modified"] = False
    plan["failover_executed"] = False
    plan["recovery_executed"] = False

    plan["planning_limitations"] = [
        "Recovery order is based on configured service dependencies.",
        "Service priority scores are advisory decision-support indicators.",
        "Regional priority scores are heuristic and use configured inventory metadata.",
        "Regional priority scores do not represent measured failure probabilities.",
        "Target pressure is derived from configured RTO and RPO objectives.",
        "RTO and RPO values are configured objectives, not measured results.",
        "Region assignments do not prove alternate-region capacity.",
        "Backup integrity and replication health are not verified here.",
        "No infrastructure recovery or failover operation is executed.",
    ]

    validation_result = validate_recovery_plan(plan)
    plan['validation'] = RecoveryPlanValidation.model_validate(
        validation_result
    ).model_dump()

    return plan


@router.get("/plan/{service_name}")
def get_recovery_plan(
    service_name: str,
    risk_score: int = Query(default=50, ge=0, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate a tenant-specific recovery recommendation."""

    result = create_recovery_plan(
        db=db,
        tenant_id=current_user.tenant_id,
        failed_service=service_name,
        risk_score=risk_score,
    )

    if result is None:
        raise HTTPException(
            status_code=404,
            detail=f"Service '{service_name}' was not found.",
        )

    return enrich_recovery_plan(result)


@router.get("/incident-plan/{incident_id}")
def get_incident_recovery_plan(
    incident_id: UUID,
    failed_service: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Generate a recovery recommendation using an existing
    tenant-owned incident and its calculated risk assessment.
    """

    incident = get_incident(
        db,
        incident_id,
        current_user.tenant_id,
    )

    if incident is None:
        raise HTTPException(
            status_code=404,
            detail="Incident not found.",
        )

    tenant_services = (
        db.query(Service)
        .filter(Service.tenant_id == current_user.tenant_id)
        .all()
    )
    tenant_regions = (
        db.query(Region)
        .filter(Region.tenant_id == current_user.tenant_id)
        .all()
    )

    risk = assess_risk(
        incident=incident,
        services=tenant_services,
        regions=tenant_regions,
    )

    plan = create_recovery_plan(
        db=db,
        tenant_id=current_user.tenant_id,
        failed_service=failed_service,
        risk_score=risk["risk_score"],
    )

    if plan is None:
        raise HTTPException(
            status_code=404,
            detail=f"Service '{failed_service}' was not found.",
        )

    plan["incident_id"] = str(incident_id)
    plan["risk_assessment"] = risk

    return enrich_recovery_plan(plan)
