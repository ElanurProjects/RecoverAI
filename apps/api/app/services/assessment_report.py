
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
    region_risk_summary = assessment["region_risk_summary"]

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
                "region": item.get("region"),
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
                "region": item.get("region"),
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
                "region": item.get("region"),
                "priority": (
                    "critical"
                    if item["resilience_exposure_score"] >= 80
                    else "high"
                    if item["resilience_exposure_score"] >= 60
                    else "medium"
                ),
                "recommendation": recommendation,
            })

    for region in region_risk_summary["regions"]:
        elevated_count = (
            region["critical_exposure_service_count"]
            + region["high_exposure_service_count"]
        )

        if region["assigned_service_count"] == 0 or elevated_count == 0:
            continue

        severity = (
            "critical"
            if region["critical_exposure_service_count"] > 0
            else "high"
        )

        findings.append({
            "type": "regional_risk_concentration",
            "severity": severity,
            "region": {
                "id": region["id"],
                "name": region["name"],
                "code": region["code"],
                "status": region["status"],
                "recovery_mode": region["recovery_mode"],
            },
            "exposure_score": region["average_exposure_score"],
            "risk_density_score": region["risk_density_score"],
            "description": (
                f"Region {region['name']} ({region['code']}) has "
                f"{elevated_count} service(s) with high or critical "
                f"exposure among {region['assigned_service_count']} "
                f"assigned service(s). Its calculated risk density is "
                f"{region['risk_density_score']}%. "
                "This is a configuration-based concentration indicator "
                "and requires technical validation."
            ),
        })

        recommendations.append({
            "service": f"Region: {region['name']} ({region['code']})",
            "region": {
                "id": region["id"],
                "name": region["name"],
                "code": region["code"],
                "status": region["status"],
                "recovery_mode": region["recovery_mode"],
            },
            "priority": severity,
            "recommendation": (
                "Review the recovery readiness, dependency concentration, "
                "documented redundancy, backup arrangements, and recovery "
                "procedures for services assigned to this region. "
                "Validate cross-region recovery options with authorized engineers."
            ),
        })

    recommendations.sort(
        key=lambda item: {
            "critical": 1,
            "high": 2,
            "medium": 3,
        }.get(item["priority"], 4)
    )

    generated_at = datetime.now(timezone.utc)

    highest_risk_region = region_risk_summary.get(
        "highest_risk_region"
    )

    highest_risk_region_summary = None

    if highest_risk_region:
        highest_risk_region_summary = {
            "id": highest_risk_region["id"],
            "name": highest_risk_region["name"],
            "code": highest_risk_region["code"],
            "risk_density_score": highest_risk_region["risk_density_score"],
            "average_exposure_score": highest_risk_region["average_exposure_score"],
            "highest_exposure_score": highest_risk_region["highest_exposure_score"],
            "risk_level": highest_risk_region["risk_level"],
        }

    return {
        "report_title": "RecoverAI Infrastructure Resilience Assessment",
        "report_id": (
            "RA-"
            + generated_at.strftime("%Y%m%d-%H%M%S")
        ),
        "tenant_id": tenant_id,
        "generated_at": generated_at.isoformat(),
        "assessment_type": (
            "Tenant-specific dependency, service exposure, "
            "and region configuration assessment"
        ),
        "executive_summary": {
            "service_count": assessment["service_count"],
            "dependency_count": assessment["dependency_count"],
            "region_count": assessment["region_count"],
            "assigned_service_count": assessment["assigned_service_count"],
            "unassigned_service_count": assessment["unassigned_service_count"],
            "potential_single_points_of_failure": (
                assessment["potential_single_points_of_failure"]
            ),
            "critical_exposure_services": len(critical_services),
            "high_exposure_services": len(high_exposure_services),
            "highest_exposure_score": assessment["highest_exposure_score"],
            "critical_regional_service_count": (
                region_risk_summary["critical_exposure_service_count"]
            ),
            "high_regional_service_count": (
                region_risk_summary["high_exposure_service_count"]
            ),
            "highest_regional_risk_density": (
                highest_risk_region["risk_density_score"]
                if highest_risk_region else 0
            ),
            "highest_risk_region": highest_risk_region_summary,
            "summary": (
                "The tenant's configured service inventory and dependency "
                "relationships identify "
                f"{assessment['potential_single_points_of_failure']} "
                "potential single points of failure. "
                f"The inventory contains {assessment['region_count']} "
                "configured region(s), with "
                f"{assessment['assigned_service_count']} service(s) assigned "
                "to a region and "
                f"{assessment['unassigned_service_count']} unassigned. "
                f"The regional assessment identifies "
                f"{region_risk_summary['critical_exposure_service_count']} "
                "critical and "
                f"{region_risk_summary['high_exposure_service_count']} "
                "high-exposure assigned service(s). "
                "Regional risk density represents the proportion of assigned "
                "services with an exposure score of 60 or higher. "
                "Prioritized resilience improvements require technical validation."
            ),
        },
        "regions": region_risk_summary["regions"],
        "region_risk_summary": region_risk_summary,
        "findings": findings,
        "service_assessments": services,
        "recommendations": recommendations,
        "scope_and_limitations": [
            "This report uses the authenticated tenant's RecoverAI service inventory, configured dependency relationships, and manually maintained region assignments.",
            "Criticality, RTO, and RPO values are configuration inputs, not independently measured production metrics.",
            "Region name, provider, location, status, and recovery mode are tenant-configured metadata and are not verified against live cloud accounts.",
            "Regional risk density is the percentage of assigned services in a region with a calculated exposure score of 60 or higher.",
            "Regional risk density is a concentration indicator, not a probability of regional failure or a measure of actual infrastructure health.",
            "No live infrastructure, cloud account, deployment topology, or monitoring platform was inspected.",
            "Backup integrity, replication health, cross-region capacity, and actual recovery performance were not verified.",
            "A dependency relationship alone does not prove that a service is a single point of failure.",
            "A region assignment does not prove that failover or failback is technically available.",
            "Services without a valid region assignment are excluded from regional density calculations and reported separately.",
            "Recommendations require validation by authorized infrastructure engineers.",
            "RecoverAI is an independent engineering and consulting initiative; this report does not represent an assessment of any third-party organization's infrastructure unless separately authorized and supplied with evidence.",
        ],
        "status": "report_generated",
        "execution_mode": "assessment_only",
    }
