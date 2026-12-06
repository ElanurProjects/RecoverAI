
# RecoverAI - Intelligent Tenant-Aware Recovery Planner

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.models import Service
from app.services.service_dependency_engine import (
    analyze_tenant_service_impact,
)


def calculate_rto_urgency(rto_minutes: int) -> int:
    """Lower RTO targets represent higher recovery urgency."""

    if rto_minutes <= 15:
        return 100
    if rto_minutes <= 60:
        return 85
    if rto_minutes <= 240:
        return 65
    if rto_minutes <= 1440:
        return 40
    return 20


def calculate_rpo_urgency(rpo_minutes: int) -> int:
    """Lower RPO targets represent higher data-loss sensitivity."""

    if rpo_minutes <= 5:
        return 100
    if rpo_minutes <= 15:
        return 85
    if rpo_minutes <= 60:
        return 65
    if rpo_minutes <= 240:
        return 40
    return 20


def get_risk_level(risk_score: int) -> str:
    if risk_score >= 80:
        return "critical"
    if risk_score >= 60:
        return "high"
    if risk_score >= 40:
        return "medium"
    return "low"


def create_recovery_plan(
    db: Session,
    tenant_id: str,
    failed_service: str,
    risk_score: int = 50,
):
    """
    Generate an intelligent recovery recommendation based on:
    - Tenant-specific service inventory
    - Service dependency relationships
    - Criticality scores
    - RTO and RPO targets
    - Incident risk score

    This function does not execute recovery operations.
    """

    normalized_name = failed_service.strip().lower()

    if not normalized_name:
        return None

    services = db.execute(
        select(Service).where(
            Service.tenant_id == tenant_id
        )
    ).scalars().all()

    service_by_name = {
        service.name.strip().lower(): service
        for service in services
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

    risk_score = max(0, min(100, int(risk_score)))
    risk_level = get_risk_level(risk_score)

    affected_records = [
        {
            "service": failed_record.name,
            "dependency_depth": 0,
            "impact_level": "failed",
            "record": failed_record,
        }
    ]

    for item in impact["impacted_services"]:
        dependent_record = service_by_name.get(
            item["service"].strip().lower()
        )

        if dependent_record is None:
            continue

        affected_records.append({
            "service": dependent_record.name,
            "dependency_depth": item["dependency_depth"],
            "impact_level": item["impact_level"],
            "record": dependent_record,
        })

    recovery_services = []

    for item in affected_records:
        service = item["record"]

        criticality = max(
            0,
            min(100, service.criticality_score),
        )

        rto_urgency = calculate_rto_urgency(
            service.rto_minutes
        )

        rpo_urgency = calculate_rpo_urgency(
            service.rpo_minutes
        )

        priority_score = round(
            criticality * 0.40
            + risk_score * 0.25
            + rto_urgency * 0.20
            + rpo_urgency * 0.15
        )

        recovery_services.append({
            "service": service.name,
            "dependency_depth": item["dependency_depth"],
            "impact_level": item["impact_level"],
            "criticality_score": criticality,
            "rto_minutes": service.rto_minutes,
            "rpo_minutes": service.rpo_minutes,
            "rto_urgency": rto_urgency,
            "rpo_urgency": rpo_urgency,
            "priority_score": priority_score,
        })

    # Dependency order takes precedence:
    # upstream services must be recovered before dependent services.
    # Within the same dependency depth, higher priority comes first.
    recovery_services.sort(
        key=lambda item: (
            item["dependency_depth"],
            -item["priority_score"],
            item["service"].lower(),
        )
    )

    steps = []

    for index, item in enumerate(recovery_services, start=1):
        if item["impact_level"] == "failed":
            action = "Restore the failed service"
            reason = (
                "This is the original failure point and must be "
                "recovered before its dependent services."
            )
        else:
            action = "Restore and verify service availability"
            reason = (
                "This service depends on the failed upstream service. "
                "Recover upstream dependencies before restoring it."
            )

        if item["rto_minutes"] <= 60:
            reason += " Its RTO target requires rapid recovery."

        if item["rpo_minutes"] <= 15:
            reason += " Its RPO target indicates high data-loss sensitivity."

        if item["criticality_score"] >= 80:
            reason += " It has high business criticality."

        steps.append({
            "step": index,
            "service": item["service"],
            "priority": index,
            "priority_score": item["priority_score"],
            "criticality_score": item["criticality_score"],
            "rto_minutes": item["rto_minutes"],
            "rpo_minutes": item["rpo_minutes"],
            "rto_urgency": item["rto_urgency"],
            "rpo_urgency": item["rpo_urgency"],
            "dependency_depth": item["dependency_depth"],
            "impact_level": item["impact_level"],
            "action": action,
            "reason": reason,
        })

    return {
        "tenant_id": tenant_id,
        "failed_service": failed_record.name,
        "risk_score": risk_score,
        "risk_level": risk_level,
        "recovery_plan": steps,
        "total_steps": len(steps),
        "priority_method": (
            "40% criticality + 25% risk + "
            "20% RTO urgency + 15% RPO urgency"
        ),
        "execution_mode": "recommendation_only",
        "status": "plan_generated",
        "analysis_basis": "tenant_database_dependency_map",
    }
