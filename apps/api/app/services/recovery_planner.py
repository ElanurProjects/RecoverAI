
# RecoverAI - Intelligent Tenant-Aware Recovery Planner

import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.models import Region, Service
from app.services.service_dependency_engine import (
    analyze_tenant_service_impact,
    get_tenant_dependency_map,
    build_dependency_safe_recovery_order,
)
from app.services.resilience_engine import assess_platform_resilience


RISK_METHOD = (
    "50% incident risk + 25% service criticality + "
    "15% RTO urgency + 10% RPO urgency"
)

PRIORITY_METHOD = (
    "40% criticality + 25% service risk + "
    "20% RTO urgency + 15% RPO urgency"
)

REGIONAL_PRIORITY_WEIGHT = 0.15

REGIONAL_PRIORITY_METHOD = (
    "Regional priority scores are derived from configured service "
    "risk exposure, region status and recovery mode. They are "
    "heuristic decision-support indicators, not measured failure "
    "probabilities or verified recovery readiness."
)

REGIONALIZED_PRIORITY_METHOD = (
    "34% service criticality + 21.25% service risk + "
    "17% RTO urgency + 12.75% RPO urgency + "
    "15% regional priority. When regional priority is unavailable, "
    "the original service priority formula is used."
)

TARGET_PRESSURE_METHOD = (
    "60% RTO urgency + 40% RPO urgency"
)

ORDERING_METHOD = (
    "Dependency-safe topological ordering; combined service and "
    "regional priority scores are used among currently ready services"
)


def _bounded_score(value, default: int = 0) -> int:
    """Normalize a score to the inclusive 0-100 range."""

    if isinstance(value, bool):
        return default

    try:
        numeric_value = float(value)
    except (TypeError, ValueError, OverflowError):
        return default

    if not math.isfinite(numeric_value):
        return default

    return max(0, min(100, round(numeric_value)))


def _non_negative_minutes(value, default: int = 0) -> int:
    """Normalize a duration without accepting booleans or negatives."""

    if isinstance(value, bool):
        return default

    try:
        numeric_value = int(value)
    except (TypeError, ValueError, OverflowError):
        return default

    return max(0, numeric_value)


def _is_number(value) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def calculate_rto_urgency(rto_minutes: int) -> int:
    """Calculate urgency from the configured RTO target."""

    minutes = _non_negative_minutes(rto_minutes)

    if minutes <= 15:
        return 100
    if minutes <= 60:
        return 85
    if minutes <= 240:
        return 65
    if minutes <= 1440:
        return 40
    return 20


def calculate_rpo_urgency(rpo_minutes: int) -> int:
    """Calculate urgency from the configured RPO target."""

    minutes = _non_negative_minutes(rpo_minutes)

    if minutes <= 5:
        return 100
    if minutes <= 15:
        return 85
    if minutes <= 60:
        return 65
    if minutes <= 240:
        return 40
    return 20


def calculate_target_pressure(
    rto_urgency: int,
    rpo_urgency: int,
) -> int:
    """
    Combine recovery-time and recovery-point target urgency.

    This is a planning heuristic, not a measured recovery capability.
    """

    score = (
        _bounded_score(rto_urgency) * 0.60
        + _bounded_score(rpo_urgency) * 0.40
    )

    return max(0, min(100, round(score)))


def get_target_pressure_level(score: int) -> str:
    if score >= 80:
        return "high"
    if score >= 60:
        return "elevated"
    if score >= 40:
        return "moderate"
    return "standard"


def get_risk_level(risk_score: int) -> str:
    score = _bounded_score(risk_score)

    if score >= 80:
        return "critical"
    if score >= 60:
        return "high"
    if score >= 40:
        return "medium"
    return "low"


def calculate_service_risk(
    incident_risk_score: int,
    criticality_score: int,
    rto_urgency: int,
    rpo_urgency: int,
) -> int:
    """
    Transparent prototype heuristic.

    This score is not a measured probability of failure.
    """

    score = (
        _bounded_score(incident_risk_score) * 0.50
        + _bounded_score(criticality_score) * 0.25
        + _bounded_score(rto_urgency) * 0.15
        + _bounded_score(rpo_urgency) * 0.10
    )

    return max(0, min(100, round(score)))


def calculate_recovery_priority(
    criticality_score: int,
    service_risk_score: int,
    rto_urgency: int,
    rpo_urgency: int,
    region_priority_score: int | None = None,
) -> dict:
    """
    Calculate a dependency-aware recovery priority.

    Regional priority contributes 15% when available.
    If it is unavailable, the original service priority formula
    is retained without assigning an artificial regional score.

    This score only orders services that are currently dependency-ready.
    It cannot override dependency constraints.
    """

    criticality = _bounded_score(criticality_score)
    service_risk = _bounded_score(service_risk_score)
    rto = _bounded_score(rto_urgency)
    rpo = _bounded_score(rpo_urgency)

    base_score = (
        criticality * 0.40
        + service_risk * 0.25
        + rto * 0.20
        + rpo * 0.15
    )

    if region_priority_score is None:
        return {
            "priority_score": round(base_score),
            "base_priority_score": round(base_score),
            "regional_priority_contribution": 0,
            "regional_priority_applied": False,
            "priority_method": PRIORITY_METHOD,
        }

    regional_score = _bounded_score(region_priority_score)

    regional_contribution = (
        regional_score * REGIONAL_PRIORITY_WEIGHT
    )

    adjusted_score = (
        base_score * (1 - REGIONAL_PRIORITY_WEIGHT)
        + regional_contribution
    )

    return {
        "priority_score": round(adjusted_score),
        "base_priority_score": round(base_score),
        "regional_priority_contribution": round(
            regional_contribution,
            2,
        ),
        "regional_priority_applied": True,
        "priority_method": REGIONALIZED_PRIORITY_METHOD,
    }


def _get_regional_priority_index(
    db: Session,
    tenant_id: str,
) -> dict:
    """
    Retrieve regional priority assessments from the resilience engine.

    Supports both flat and nested region assessment structures.
    A region is included only when a valid numeric priority score
    is available.

    If regional assessment data is unavailable, return an empty index.
    """

    try:
        assessment = assess_platform_resilience(
            db=db,
            tenant_id=tenant_id,
        )
    except Exception:
        return {}

    if not isinstance(assessment, dict):
        return {}

    region_summary = assessment.get("region_risk_summary", {})

    if not isinstance(region_summary, dict):
        region_summary = {}

    candidates = []

    for key in (
        "regional_priority_assessments",
        "regions",
    ):
        value = assessment.get(key)

        if isinstance(value, list):
            candidates.extend(value)

        nested_value = region_summary.get(key)

        if isinstance(nested_value, list):
            candidates.extend(nested_value)

    priority_index = {}

    for item in candidates:
        if not isinstance(item, dict):
            continue

        region = item.get("region")

        if not isinstance(region, dict):
            region = {}

        region_id = (
            item.get("region_id")
            or item.get("id")
            or region.get("id")
            or region.get("region_id")
        )

        if region_id is None:
            continue

        score_candidates = (
            item.get("region_priority_score"),
            item.get("priority_score"),
            region.get("region_priority_score"),
            region.get("priority_score"),
        )

        score = next(
            (
                candidate
                for candidate in score_candidates
                if _is_number(candidate)
            ),
            None,
        )

        if score is None:
            continue

        level = (
            item.get("region_priority_level")
            or item.get("priority_level")
            or region.get("region_priority_level")
            or region.get("priority_level")
        )

        rank = (
            item.get("region_priority_rank")
            if item.get("region_priority_rank") is not None
            else item.get("priority_rank")
        )

        if rank is None:
            rank = (
                region.get("region_priority_rank")
                if region.get("region_priority_rank") is not None
                else region.get("priority_rank")
            )

        components = (
            item.get("region_priority_components")
            or item.get("priority_components")
            or region.get("region_priority_components")
            or region.get("priority_components")
            or {}
        )

        reasons = (
            item.get("region_priority_reasons")
            or item.get("priority_reasons")
            or region.get("region_priority_reasons")
            or region.get("priority_reasons")
            or []
        )

        priority_index[str(region_id)] = {
            "region_priority_score": _bounded_score(score),
            "region_priority_level": level,
            "region_priority_rank": (
                rank if _is_number(rank) else None
            ),
            "region_priority_components": (
                components if isinstance(components, dict) else {}
            ),
            "region_priority_reasons": (
                reasons if isinstance(reasons, list) else []
            ),
        }

    return priority_index


def _build_region_context(
    region: Region | None,
    regional_priority: dict | None = None,
) -> dict | None:
    if region is None:
        return None

    regional_priority = regional_priority or {}

    return {
        "id": str(region.id),
        "name": region.name,
        "code": region.code,
        "cloud_provider": region.cloud_provider,
        "location": region.location,
        "status": region.status,
        "recovery_mode": region.recovery_mode,
        "region_priority_score": regional_priority.get(
            "region_priority_score"
        ),
        "region_priority_level": regional_priority.get(
            "region_priority_level"
        ),
        "region_priority_rank": regional_priority.get(
            "region_priority_rank"
        ),
        "region_priority_components": regional_priority.get(
            "region_priority_components",
            {},
        ),
        "region_priority_reasons": regional_priority.get(
            "region_priority_reasons",
            [],
        ),
    }


def _build_service_target_profile(
    rto_minutes: int,
    rpo_minutes: int,
) -> dict:
    rto = _non_negative_minutes(rto_minutes)
    rpo = _non_negative_minutes(rpo_minutes)

    rto_urgency = calculate_rto_urgency(rto)
    rpo_urgency = calculate_rpo_urgency(rpo)

    pressure_score = calculate_target_pressure(
        rto_urgency=rto_urgency,
        rpo_urgency=rpo_urgency,
    )

    return {
        "rto_minutes": rto,
        "rpo_minutes": rpo,
        "rto_urgency": rto_urgency,
        "rpo_urgency": rpo_urgency,
        "target_pressure_score": pressure_score,
        "target_pressure_level": get_target_pressure_level(
            pressure_score
        ),
        "target_pressure_method": TARGET_PRESSURE_METHOD,
    }


def create_recovery_plan(
    db: Session,
    tenant_id: str,
    failed_service: str,
    risk_score: int = 50,
):
    """
    Generate a tenant-aware recovery recommendation.

    Regional priority contributes to recovery ordering when available.
    Dependency constraints always take precedence.

    Region assignment and regional priority are planning context only.
    They do not prove that a region has sufficient capacity or is
    capable of failover.

    No infrastructure changes or recovery operations are executed.
    """

    if not isinstance(failed_service, str) or not failed_service.strip():
        return None

    normalized_name = failed_service.strip().casefold()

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
        service.name.strip().casefold(): service
        for service in services
        if isinstance(service.name, str) and service.name.strip()
    }

    region_by_id = {
        region.id: region
        for region in regions
    }

    failed_record = service_by_name.get(normalized_name)

    if failed_record is None:
        return None

    impact = analyze_tenant_service_impact(
        db=db,
        tenant_id=tenant_id,
        service_name=failed_record.name,
    )

    if impact is None:
        return None

    regional_priority_index = _get_regional_priority_index(
        db=db,
        tenant_id=tenant_id,
    )

    regional_priority_available = any(
        item.get("region_priority_score") is not None
        for item in regional_priority_index.values()
    )

    incident_risk_score = _bounded_score(
        risk_score,
        default=50,
    )

    affected_records = [
        {
            "service": failed_record.name,
            "dependency_depth": 0,
            "impact_level": "failed",
            "record": failed_record,
        }
    ]

    for item in impact.get("impacted_services", []):
        if not isinstance(item, dict):
            continue

        impacted_name = item.get("service")

        if not isinstance(impacted_name, str) or not impacted_name.strip():
            continue

        dependent_record = service_by_name.get(
            impacted_name.strip().casefold()
        )

        if dependent_record is None:
            continue

        affected_records.append({
            "service": dependent_record.name,
            "dependency_depth": _non_negative_minutes(
                item.get("dependency_depth")
            ),
            "impact_level": item.get(
                "impact_level",
                "indirect",
            ),
            "record": dependent_record,
        })

    recovery_services = []
    priority_by_service = {}

    for item in affected_records:
        service = item["record"]
        region = region_by_id.get(service.region_id)

        regional_priority = (
            regional_priority_index.get(str(region.id), {})
            if region is not None
            else {}
        )

        region_context = _build_region_context(
            region,
            regional_priority,
        )

        criticality = _bounded_score(
            service.criticality_score
        )

        target_profile = _build_service_target_profile(
            rto_minutes=service.rto_minutes,
            rpo_minutes=service.rpo_minutes,
        )

        rto_urgency = target_profile["rto_urgency"]
        rpo_urgency = target_profile["rpo_urgency"]

        service_risk_score = calculate_service_risk(
            incident_risk_score=incident_risk_score,
            criticality_score=criticality,
            rto_urgency=rto_urgency,
            rpo_urgency=rpo_urgency,
        )

        priority_result = calculate_recovery_priority(
            criticality_score=criticality,
            service_risk_score=service_risk_score,
            rto_urgency=rto_urgency,
            rpo_urgency=rpo_urgency,
            region_priority_score=regional_priority.get(
                "region_priority_score"
            ),
        )

        priority_score = priority_result["priority_score"]

        recovery_item = {
            "service": service.name,
            "dependency_depth": item["dependency_depth"],
            "impact_level": item["impact_level"],
            "criticality_score": criticality,
            "incident_risk_score": incident_risk_score,
            "service_risk_score": service_risk_score,
            "service_risk_level": get_risk_level(
                service_risk_score
            ),
            **target_profile,
            **priority_result,
            "region": region_context,
            "region_id": (
                region_context["id"]
                if region_context
                else None
            ),
            "region_name": (
                region_context["name"]
                if region_context
                else None
            ),
            "region_code": (
                region_context["code"]
                if region_context
                else None
            ),
            "region_status": (
                region_context["status"]
                if region_context
                else None
            ),
            "region_recovery_mode": (
                region_context["recovery_mode"]
                if region_context
                else None
            ),
            "region_assignment_status": (
                "assigned"
                if region_context
                else "unassigned"
            ),
            "region_priority_score": regional_priority.get(
                "region_priority_score"
            ),
            "region_priority_level": regional_priority.get(
                "region_priority_level"
            ),
            "region_priority_rank": regional_priority.get(
                "region_priority_rank"
            ),
            "region_priority_components": regional_priority.get(
                "region_priority_components",
                {},
            ),
            "region_priority_reasons": regional_priority.get(
                "region_priority_reasons",
                [],
            ),
        }

        recovery_services.append(recovery_item)
        priority_by_service[service.name] = priority_score

    service_risk_assessments = [
        {
            "service": item["service"],
            "incident_risk_score": item["incident_risk_score"],
            "service_risk_score": item["service_risk_score"],
            "service_risk_level": item["service_risk_level"],
            "criticality_score": item["criticality_score"],
            "rto_minutes": item["rto_minutes"],
            "rpo_minutes": item["rpo_minutes"],
            "rto_urgency": item["rto_urgency"],
            "rpo_urgency": item["rpo_urgency"],
            "target_pressure_score": item["target_pressure_score"],
            "target_pressure_level": item["target_pressure_level"],
            "target_pressure_method": item["target_pressure_method"],
            "priority_score": item["priority_score"],
            "base_priority_score": item["base_priority_score"],
            "regional_priority_contribution": item[
                "regional_priority_contribution"
            ],
            "regional_priority_applied": item[
                "regional_priority_applied"
            ],
            "priority_method": item["priority_method"],
            "dependency_depth": item["dependency_depth"],
            "region": item["region"],
            "region_id": item["region_id"],
            "region_name": item["region_name"],
            "region_code": item["region_code"],
            "region_status": item["region_status"],
            "region_recovery_mode": item["region_recovery_mode"],
            "region_assignment_status": item[
                "region_assignment_status"
            ],
            "region_priority_score": item[
                "region_priority_score"
            ],
            "region_priority_level": item[
                "region_priority_level"
            ],
            "region_priority_rank": item[
                "region_priority_rank"
            ],
            "region_priority_components": item[
                "region_priority_components"
            ],
            "region_priority_reasons": item[
                "region_priority_reasons"
            ],
        }
        for item in recovery_services
    ]

    failed_service_assessment = next(
        (
            item
            for item in service_risk_assessments
            if item["service"].strip().casefold() == normalized_name
        ),
        None,
    )

    failed_service_region_context = (
        failed_service_assessment.get("region")
        if failed_service_assessment
        else None
    )

    regional_priority_applied_count = sum(
        1
        for item in service_risk_assessments
        if item["regional_priority_applied"]
    )

    regional_priority_coverage = (
        round(
            regional_priority_applied_count
            / len(service_risk_assessments)
            * 100,
            2,
        )
        if service_risk_assessments
        else 0
    )

    dependency_map = get_tenant_dependency_map(
        db=db,
        tenant_id=tenant_id,
    )

    ordering_result = build_dependency_safe_recovery_order(
        dependency_map=dependency_map,
        services_to_recover=[
            item["service"]
            for item in recovery_services
        ],
        priority_by_service=priority_by_service,
    )

    common_result = {
        "tenant_id": tenant_id,
        "failed_service": failed_record.name,
        "risk_score": incident_risk_score,
        "risk_level": get_risk_level(incident_risk_score),
        "failed_service_region": failed_service_assessment,
        "failed_service_region_context": failed_service_region_context,
        "service_risk_assessments": service_risk_assessments,
        "service_risk_assessment_count": len(
            service_risk_assessments
        ),
        "risk_method": RISK_METHOD,
        "priority_method": PRIORITY_METHOD,
        "regionalized_priority_method": REGIONALIZED_PRIORITY_METHOD,
        "target_pressure_method": TARGET_PRESSURE_METHOD,
        "regional_priority_method": REGIONAL_PRIORITY_METHOD,
        "regional_priority_available": regional_priority_available,
        "regional_priority_applied_count": (
            regional_priority_applied_count
        ),
        "regional_priority_coverage_percent": (
            regional_priority_coverage
        ),
        "ordering_method": ORDERING_METHOD,
        "execution_mode": "recommendation_only",
        "analysis_basis": "tenant_database_dependency_map",
        "infrastructure_modified": False,
        "failover_executed": False,
        "recovery_executed": False,
    }

    if ordering_result["cycle_detected"]:
        return {
            **common_result,
            "recovery_plan": [],
            "total_steps": 0,
            "status": "recovery_order_blocked",
            "cycle_detected": True,
            "blocked_services": ordering_result["blocked_services"],
            "message": (
                "A dependency cycle prevents a safe recovery order. "
                "Service risk, target pressure and regional priority "
                "details are available, but recovery steps cannot be "
                "safely ordered until the dependency configuration "
                "is corrected."
            ),
        }

    recovery_by_name = {
        item["service"].strip().casefold(): item
        for item in recovery_services
    }

    ordered_recovery_services = [
        recovery_by_name[name.strip().casefold()]
        for name in ordering_result["ordered_services"]
        if name.strip().casefold() in recovery_by_name
    ]

    steps = []

    for index, item in enumerate(
        ordered_recovery_services,
        start=1,
    ):
        if item["impact_level"] == "failed":
            action = "Restore the failed service"
            reason = (
                "This is the original failure point and must be "
                "recovered before its dependent services."
            )
        else:
            action = "Restore and verify service availability"
            reason = (
                "This service is affected by the original failure. "
                "Its configured upstream dependencies must be "
                "available before recovery."
            )

        if item["rto_minutes"] <= 60:
            reason += " Its RTO target requires rapid recovery."

        if item["rpo_minutes"] <= 15:
            reason += (
                " Its RPO target indicates high data-loss sensitivity."
            )

        if item["target_pressure_level"] == "high":
            reason += (
                " Combined RTO and RPO target pressure is high."
            )
        elif item["target_pressure_level"] == "elevated":
            reason += (
                " Combined RTO and RPO target pressure is elevated."
            )

        if item["criticality_score"] >= 80:
            reason += " It has high business criticality."

        if item["region_assignment_status"] == "unassigned":
            reason += (
                " No region is assigned; regional placement needs review."
            )

        if item["regional_priority_applied"]:
            reason += (
                " Its assigned region's priority score contributes "
                f"{REGIONAL_PRIORITY_WEIGHT * 100:.0f}% to the "
                "recovery priority calculation."
            )

            reason += (
                f" The regional priority score is "
                f"{item['region_priority_score']}."
            )

        steps.append({
            "step": index,
            "service": item["service"],
            "priority": index,
            "priority_score": item["priority_score"],
            "base_priority_score": item["base_priority_score"],
            "regional_priority_contribution": item[
                "regional_priority_contribution"
            ],
            "regional_priority_applied": item[
                "regional_priority_applied"
            ],
            "priority_method": item["priority_method"],
            "criticality_score": item["criticality_score"],
            "incident_risk_score": item["incident_risk_score"],
            "service_risk_score": item["service_risk_score"],
            "service_risk_level": item["service_risk_level"],
            "rto_minutes": item["rto_minutes"],
            "rpo_minutes": item["rpo_minutes"],
            "rto_urgency": item["rto_urgency"],
            "rpo_urgency": item["rpo_urgency"],
            "target_pressure_score": item["target_pressure_score"],
            "target_pressure_level": item["target_pressure_level"],
            "target_pressure_method": item["target_pressure_method"],
            "dependency_depth": item["dependency_depth"],
            "impact_level": item["impact_level"],
            "region": item["region"],
            "region_id": item["region_id"],
            "region_name": item["region_name"],
            "region_code": item["region_code"],
            "region_status": item["region_status"],
            "region_recovery_mode": item["region_recovery_mode"],
            "region_assignment_status": item[
                "region_assignment_status"
            ],
            "region_priority_score": item[
                "region_priority_score"
            ],
            "region_priority_level": item[
                "region_priority_level"
            ],
            "region_priority_rank": item[
                "region_priority_rank"
            ],
            "region_priority_components": item[
                "region_priority_components"
            ],
            "region_priority_reasons": item[
                "region_priority_reasons"
            ],
            "action": action,
            "reason": reason,
        })

    return {
        **common_result,
        "recovery_plan": steps,
        "total_steps": len(steps),
        "status": "plan_generated",
        "cycle_detected": False,
        "blocked_services": [],
    }
