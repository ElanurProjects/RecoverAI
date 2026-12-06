
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.services.resilience_engine import assess_platform_resilience


def generate_resilience_report(
    db: Session,
    tenant_id: str,
):
    assessment = assess_platform_resilience(
        db=db,
        tenant_id=tenant_id,
    )

    services = assessment["service_assessments"]

    critical_services = [
        item for item in services
        if item["resilience_exposure_score"] >= 80
    ]

    high_exposure_services = [
        item for item in services
        if 60 <= item["resilience_exposure_score"] < 80
    ]

    findings = []

    for item in services:
        if item["potential_single_point_of_failure"]:
            findings.append({
                "type": "potential_single_point_of_failure",
                "severity": (
                    "critical"
                    if item["resilience_exposure_score"] >= 80
                    else "high"
                ),
                "service": item["service"],
                "exposure_score": item["resilience_exposure_score"],
                "description": (
                    f"{item['service']} has "
                    f"{item['direct_dependents']} direct dependent service(s). "
                    "An outage may affect downstream components. "
                    "This relationship requires architectural validation."
                ),
            })

        if item["resilience_exposure_score"] >= 80:
            findings.append({
                "type": "high_resilience_exposure",
                "severity": "critical",
                "service": item["service"],
                "exposure_score": item["resilience_exposure_score"],
                "description": (
                    f"{item['service']} has a high calculated "
                    "resilience exposure score based on configured "
                    "criticality and dependency relationships."
                ),
            })

    recommendations = []

    for item in services:
        for recommendation in item["recommendations"]:
            recommendations.append({
                "service": item["service"],
                "priority": (
                    "critical"
                    if item["resilience_exposure_score"] >= 80
                    else "high"
                    if item["resilience_exposure_score"] >= 60
                    else "medium"
                ),
                "recommendation": recommendation,
            })

    recommendations.sort(
        key=lambda item: {
            "critical": 1,
            "high": 2,
            "medium": 3,
        }.get(item["priority"], 4)
    )

    generated_at = datetime.now(timezone.utc)

    return {
        "report_title": "RecoverAI Infrastructure Resilience Assessment",
        "report_id": (
            "RA-"
            + generated_at.strftime("%Y%m%d-%H%M%S")
        ),
        "tenant_id": tenant_id,
        "generated_at": generated_at.isoformat(),
        "assessment_type": "Tenant-specific dependency-based prototype assessment",
        "executive_summary": {
            "service_count": assessment["service_count"],
            "dependency_count": assessment["dependency_count"],
            "potential_single_points_of_failure": (
                assessment["potential_single_points_of_failure"]
            ),
            "critical_exposure_services": len(critical_services),
            "high_exposure_services": len(high_exposure_services),
            "highest_exposure_score": assessment["highest_exposure_score"],
            "summary": (
                "The tenant's configured service inventory and dependency "
                "relationships identify "
                f"{assessment['potential_single_points_of_failure']} "
                "potential single points of failure. "
                "Prioritized resilience improvements are recommended "
                "for technical validation."
            ),
        },
        "findings": findings,
        "service_assessments": services,
        "recommendations": recommendations,
        "scope_and_limitations": [
            "This report uses the authenticated tenant's RecoverAI service inventory and configured dependency relationships.",
            "Criticality, RTO, and RPO values are configuration inputs, not independently measured production metrics.",
            "No live infrastructure, cloud account, deployment topology, or monitoring platform was inspected.",
            "Backup integrity, replication health, and actual recovery performance were not verified.",
            "A dependency relationship alone does not prove that a service is a single point of failure.",
            "Recommendations require validation by authorized infrastructure engineers.",
            "RecoverAI is an independent engineering and consulting initiative; this report does not represent an assessment of any third-party organization's infrastructure unless separately authorized and supplied with evidence.",
        ],
        "status": "report_generated",
        "execution_mode": "assessment_only",
    }
