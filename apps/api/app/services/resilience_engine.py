
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.models import Service
from app.services.service_dependency_engine import (
    get_tenant_dependency_map,
    analyze_tenant_service_impact,
)


def assess_service_resilience(
    db: Session,
    tenant_id: str,
    service_name: str,
):
    normalized_name = service_name.strip().lower()

    statement = select(Service).where(
        Service.tenant_id == tenant_id,
        Service.name.ilike(normalized_name),
    )
    service = db.execute(statement).scalar_one_or_none()

    if service is None:
        return None

    dependency_map = get_tenant_dependency_map(db, tenant_id)

    impact = analyze_tenant_service_impact(
        db,
        tenant_id,
        service.name,
    )

    if impact is None:
        impact = {
            "impacted_services": [],
            "impacted_count": 0,
        }

    direct_dependents = [
        edge["dependent_service"]
        for edge in dependency_map["dependencies"]
        if edge["dependency"].lower() == service.name.lower()
    ]

    impact_count = impact["impacted_count"]
    criticality = service.criticality_score

    exposure_score = min(
        100,
        round(
            criticality * 0.5
            + min(impact_count * 20, 100) * 0.5
        ),
    )

    recommendations = []

    if direct_dependents:
        recommendations.append(
            "Review redundancy and alternative recovery paths for this service."
        )

    if impact_count >= 2:
        recommendations.append(
            "Prioritize recovery planning because multiple downstream services may be affected."
        )

    if service.rpo_minutes <= 15:
        recommendations.append(
            "Validate backup frequency and data recovery procedures against the configured RPO target."
        )

    if service.rto_minutes <= 60:
        recommendations.append(
            "Review whether the documented recovery procedure can meet the configured RTO target."
        )

    if not recommendations:
        recommendations.append(
            "Document the recovery procedure and periodically review service dependencies."
        )

    return {
        "service": service.name,
        "environment": service.environment,
        "operational_status": service.status,
        "criticality_score": criticality,
        "rto_minutes": service.rto_minutes,
        "rpo_minutes": service.rpo_minutes,
        "direct_dependents": len(direct_dependents),
        "dependent_services": direct_dependents,
        "downstream_impact_count": impact_count,
        "resilience_exposure_score": exposure_score,
        "potential_single_point_of_failure": bool(direct_dependents),
        "impacted_services": impact["impacted_services"],
        "recommendations": recommendations,
        "assessment_basis": "Tenant service inventory and configured dependency relationships",
        "assessment_limitations": [
            "This is a configuration-based heuristic assessment.",
            "It does not inspect live infrastructure, deployment topology, redundancy, or actual backup health.",
            "A dependency relationship alone does not prove that a service is a single point of failure.",
        ],
        "status": "assessment_generated",
    }


def assess_platform_resilience(
    db: Session,
    tenant_id: str,
):
    dependency_map = get_tenant_dependency_map(db, tenant_id)

    assessments = [
        assess_service_resilience(db, tenant_id, service_name)
        for service_name in dependency_map["services"]
    ]

    assessments = [
        item for item in assessments
        if item is not None
    ]

    assessments.sort(
        key=lambda item: item["resilience_exposure_score"],
        reverse=True,
    )

    exposed_services = [
        item for item in assessments
        if item["potential_single_point_of_failure"]
    ]

    return {
        "platform": "RecoverAI",
        "tenant_id": tenant_id,
        "service_count": len(assessments),
        "dependency_count": dependency_map["dependency_count"],
        "potential_single_points_of_failure": len(exposed_services),
        "highest_exposure_score": (
            assessments[0]["resilience_exposure_score"]
            if assessments else 0
        ),
        "service_assessments": assessments,
        "assessment_basis": "Tenant service inventory and configured dependency relationships",
        "assessment_limitations": [
            "Scores are heuristic indicators, not measured production reliability metrics.",
            "The assessment does not inspect live infrastructure or verify redundancy and backup health.",
            "Potential single points of failure require architectural validation.",
        ],
        "status": "assessment_generated",
    }
