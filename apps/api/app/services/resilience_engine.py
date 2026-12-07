
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.models import Region, Service
from app.services.service_dependency_engine import (
    get_tenant_dependency_map,
    analyze_tenant_service_impact,
)


CRITICAL_EXPOSURE_THRESHOLD = 80
HIGH_EXPOSURE_THRESHOLD = 60

REGION_PRIORITY_WEIGHTS = {
    "risk_density": 0.30,
    "average_exposure": 0.25,
    "critical_exposure": 0.20,
    "highest_exposure": 0.15,
    "region_status": 0.05,
    "recovery_mode": 0.05,
}

REGION_STATUS_SCORES = {
    "active": 0,
    "degraded": 65,
    "unavailable": 100,
    "inactive": 35,
}

RECOVERY_MODE_SCORES = {
    "active-active": 10,
    "active-passive": 35,
    "pilot-light": 65,
    "backup-restore": 100,
}


def _normalize_value(value, default=""):
    if value is None:
        return default

    return str(value).strip().lower()


def _get_region_details(
    db: Session,
    tenant_id: str,
    region_id,
):
    if region_id is None:
        return None

    statement = select(Region).where(
        Region.id == region_id,
        Region.tenant_id == tenant_id,
    )

    region = db.execute(statement).scalar_one_or_none()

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


def _get_exposure_level(score: int) -> str:
    if score >= CRITICAL_EXPOSURE_THRESHOLD:
        return "critical"

    if score >= HIGH_EXPOSURE_THRESHOLD:
        return "high"

    return "moderate"


def _bounded_score(value) -> int:
    try:
        score = int(round(float(value)))
    except (TypeError, ValueError, OverflowError):
        return 0

    return max(0, min(100, score))


def _get_region_status_score(status_value: str) -> int:
    normalized = _normalize_value(status_value)
    return REGION_STATUS_SCORES.get(normalized, 35)


def _get_recovery_mode_score(recovery_mode: str) -> int:
    normalized = _normalize_value(recovery_mode)
    return RECOVERY_MODE_SCORES.get(normalized, 50)


def _get_region_priority_level(score: int) -> str:
    if score >= 75:
        return "critical"

    if score >= 50:
        return "high"

    if score >= 25:
        return "moderate"

    return "low"


def _calculate_region_priority(summary: dict) -> dict:
    service_count = summary["assigned_service_count"]

    if service_count == 0:
        return {
            "region_priority_score": 0,
            "region_priority_level": "not_assessed",
            "region_priority_components": {},
            "region_priority_reasons": [
                "No services are currently assigned to this region."
            ],
        }

    critical_share = round(
        summary["critical_exposure_service_count"]
        / service_count
        * 100
    )

    components = {
        "risk_density": _bounded_score(
            summary["risk_density_score"]
        ),
        "average_exposure": _bounded_score(
            summary["average_exposure_score"]
        ),
        "critical_exposure": _bounded_score(critical_share),
        "highest_exposure": _bounded_score(
            summary["highest_exposure_score"]
        ),
        "region_status": _get_region_status_score(
            summary["status"]
        ),
        "recovery_mode": _get_recovery_mode_score(
            summary["recovery_mode"]
        ),
    }

    weighted_score = sum(
        components[key] * weight
        for key, weight in REGION_PRIORITY_WEIGHTS.items()
    )

    priority_score = _bounded_score(weighted_score)

    reasons = []

    normalized_status = _normalize_value(summary["status"])
    normalized_recovery_mode = _normalize_value(
        summary["recovery_mode"]
    )

    if normalized_status == "unavailable":
        reasons.append(
            "The region is marked as unavailable."
        )
    elif normalized_status == "degraded":
        reasons.append(
            "The region is marked as degraded."
        )
    elif normalized_status == "inactive":
        reasons.append(
            "The region is marked as inactive."
        )

    if summary["critical_exposure_service_count"] > 0:
        reasons.append(
            f'{summary["critical_exposure_service_count"]} assigned '
            "service(s) have critical exposure scores."
        )

    if summary["risk_density_score"] >= 50:
        reasons.append(
            "At least half of the assigned services have elevated exposure."
        )

    if summary["highest_exposure_score"] >= CRITICAL_EXPOSURE_THRESHOLD:
        reasons.append(
            "The region contains at least one critically exposed service."
        )

    if normalized_recovery_mode == "backup-restore":
        reasons.append(
            "The configured recovery mode is backup-restore."
        )
    elif normalized_recovery_mode == "pilot-light":
        reasons.append(
            "The configured recovery mode is pilot-light."
        )

    if not reasons:
        reasons.append(
            "Priority is based on the region's configured service exposure "
            "and recovery metadata."
        )

    return {
        "region_priority_score": priority_score,
        "region_priority_level": _get_region_priority_level(
            priority_score
        ),
        "region_priority_components": components,
        "region_priority_reasons": reasons,
    }


def _build_region_risk_summary(
    regions: list[Region],
    assessments: list[dict],
) -> dict:
    summaries_by_id = {}

    for region in regions:
        region_id = str(region.id)

        summaries_by_id[region_id] = {
            "id": region_id,
            "name": region.name,
            "code": region.code,
            "cloud_provider": region.cloud_provider,
            "location": region.location,
            "status": region.status,
            "recovery_mode": region.recovery_mode,
            "assigned_service_count": 0,
            "critical_exposure_service_count": 0,
            "high_exposure_service_count": 0,
            "moderate_exposure_service_count": 0,
            "average_exposure_score": 0,
            "highest_exposure_score": 0,
            "risk_density_score": 0,
            "risk_level": "no_assigned_services",
            "services": [],
        }

    unassigned_services = []

    for item in assessments:
        region = item.get("region")

        score = _bounded_score(
            item.get("resilience_exposure_score", 0)
        )

        service_name = item.get("service")

        region_id = (
            str(region.get("id"))
            if isinstance(region, dict) and region.get("id") is not None
            else None
        )

        if (
            region_id is None
            or region_id not in summaries_by_id
        ):
            unassigned_services.append({
                "service": service_name,
                "resilience_exposure_score": score,
                "exposure_level": _get_exposure_level(score),
            })
            continue

        summary = summaries_by_id[region_id]

        summary["assigned_service_count"] += 1

        summary["highest_exposure_score"] = max(
            summary["highest_exposure_score"],
            score,
        )

        summary["services"].append({
            "service": service_name,
            "resilience_exposure_score": score,
            "exposure_level": _get_exposure_level(score),
        })

        if score >= CRITICAL_EXPOSURE_THRESHOLD:
            summary["critical_exposure_service_count"] += 1
        elif score >= HIGH_EXPOSURE_THRESHOLD:
            summary["high_exposure_service_count"] += 1
        else:
            summary["moderate_exposure_service_count"] += 1

    for summary in summaries_by_id.values():
        service_count = summary["assigned_service_count"]

        if service_count == 0:
            continue

        total_exposure = sum(
            item["resilience_exposure_score"]
            for item in summary["services"]
        )

        summary["average_exposure_score"] = round(
            total_exposure / service_count
        )

        elevated_count = (
            summary["critical_exposure_service_count"]
            + summary["high_exposure_service_count"]
        )

        summary["risk_density_score"] = round(
            elevated_count / service_count * 100
        )

        if summary["critical_exposure_service_count"] > 0:
            summary["risk_level"] = "critical"
        elif summary["high_exposure_service_count"] > 0:
            summary["risk_level"] = "high"
        else:
            summary["risk_level"] = "moderate"

        summary["services"].sort(
            key=lambda item: (
                item["resilience_exposure_score"],
                item["service"] or "",
            ),
            reverse=True,
        )

        summary.update(
            _calculate_region_priority(summary)
        )

    region_summaries = list(summaries_by_id.values())

    region_summaries.sort(
        key=lambda item: (
            item["region_priority_score"],
            item["risk_density_score"],
            item["average_exposure_score"],
            item["highest_exposure_score"],
            item["name"].lower(),
            item["id"],
        ),
        reverse=True,
    )

    # Assign consecutive ranks only to regions with assigned services.
    assessed_regions = [
        item
        for item in region_summaries
        if item["assigned_service_count"] > 0
    ]

    for index, summary in enumerate(assessed_regions, start=1):
        summary["region_priority_rank"] = index

    for summary in region_summaries:
        if summary["assigned_service_count"] == 0:
            summary["region_priority_rank"] = None

    assigned_service_count = sum(
        item["assigned_service_count"]
        for item in region_summaries
    )

    critical_service_count = sum(
        item["critical_exposure_service_count"]
        for item in region_summaries
    )

    high_service_count = sum(
        item["high_exposure_service_count"]
        for item in region_summaries
    )

    moderate_service_count = sum(
        item["moderate_exposure_service_count"]
        for item in region_summaries
    )

    # Keep the same ordering in both lists so dashboard and API
    # consumers receive consistent regional priority rankings.
    highest_risk_region = (
        assessed_regions[0]
        if assessed_regions
        else None
    )

    average_region_priority_score = (
        round(
            sum(
                item["region_priority_score"]
                for item in assessed_regions
            ) / len(assessed_regions)
        )
        if assessed_regions
        else 0
    )

    priority_level_counts = {
        "critical": 0,
        "high": 0,
        "moderate": 0,
        "low": 0,
        "not_assessed": (
            len(region_summaries) - len(assessed_regions)
        ),
    }

    for item in assessed_regions:
        level = item["region_priority_level"]

        if level in priority_level_counts:
            priority_level_counts[level] += 1

    return {
        "region_count": len(region_summaries),
        "assessed_region_count": len(assessed_regions),
        "assigned_service_count": assigned_service_count,
        "unassigned_service_count": len(unassigned_services),
        "critical_exposure_service_count": critical_service_count,
        "high_exposure_service_count": high_service_count,
        "moderate_exposure_service_count": moderate_service_count,
        "average_region_priority_score": average_region_priority_score,
        "highest_risk_region": highest_risk_region,
        "priority_level_counts": priority_level_counts,
        "regions": region_summaries,
        "regional_priority_assessments": assessed_regions,
        "unassigned_services": unassigned_services,
        "priority_method": {
            "weights": REGION_PRIORITY_WEIGHTS,
            "region_status_scores": REGION_STATUS_SCORES,
            "recovery_mode_scores": RECOVERY_MODE_SCORES,
            "description": (
                "Regional priority is a weighted heuristic using risk "
                "density, average exposure, critical exposure concentration, "
                "maximum exposure, configured region status, and configured "
                "recovery mode."
            ),
        },
        "method": (
            "Risk density is the percentage of assigned services in a region "
            "with an exposure score of 60 or higher. Average and maximum "
            "exposure scores are reported separately."
        ),
        "limitations": [
            "Regional priority is a configuration-based heuristic, not a measured probability of regional failure.",
            "The score does not establish actual recovery readiness or available failover capacity.",
            "Region status and recovery mode are manually maintained metadata.",
            "The calculation does not verify live capacity, replication, backup health, or failover readiness.",
            "Services without a valid region assignment are reported separately.",
            "Priority scores support decision-making and require engineering validation before operational use.",
        ],
    }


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

    dependency_map = get_tenant_dependency_map(
        db,
        tenant_id,
    )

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

    region = _get_region_details(
        db=db,
        tenant_id=tenant_id,
        region_id=service.region_id,
    )

    return {
        "service": service.name,
        "environment": service.environment,
        "operational_status": service.status,
        "criticality_score": criticality,
        "rto_minutes": service.rto_minutes,
        "rpo_minutes": service.rpo_minutes,
        "region": region,
        "region_assignment_status": (
            "assigned" if region else "unassigned"
        ),
        "direct_dependents": len(direct_dependents),
        "dependent_services": direct_dependents,
        "downstream_impact_count": impact_count,
        "resilience_exposure_score": exposure_score,
        "exposure_level": _get_exposure_level(exposure_score),
        "potential_single_point_of_failure": bool(direct_dependents),
        "impacted_services": impact["impacted_services"],
        "recommendations": recommendations,
        "assessment_basis": (
            "Tenant service inventory, configured dependency relationships, "
            "and manually maintained region assignments"
        ),
        "assessment_limitations": [
            "This is a configuration-based heuristic assessment.",
            "It does not inspect live infrastructure, deployment topology, redundancy, or actual backup health.",
            "A dependency relationship alone does not prove that a service is a single point of failure.",
            "Region status and provider information are tenant-configured metadata, not live health telemetry.",
        ],
        "status": "assessment_generated",
    }


def assess_platform_resilience(
    db: Session,
    tenant_id: str,
):
    dependency_map = get_tenant_dependency_map(
        db,
        tenant_id,
    )

    assessments = [
        assess_service_resilience(
            db,
            tenant_id,
            service_name,
        )
        for service_name in dependency_map["services"]
    ]

    assessments = [
        item
        for item in assessments
        if item is not None
    ]

    assessments.sort(
        key=lambda item: item["resilience_exposure_score"],
        reverse=True,
    )

    exposed_services = [
        item
        for item in assessments
        if item["potential_single_point_of_failure"]
    ]

    region_statement = (
        select(Region)
        .where(Region.tenant_id == tenant_id)
        .order_by(Region.name)
    )

    regions = db.execute(
        region_statement
    ).scalars().all()

    region_risk_summary = _build_region_risk_summary(
        regions=regions,
        assessments=assessments,
    )

    return {
        "platform": "RecoverAI",
        "tenant_id": tenant_id,
        "service_count": len(assessments),
        "dependency_count": dependency_map["dependency_count"],
        "region_count": region_risk_summary["region_count"],
        "assigned_service_count": (
            region_risk_summary["assigned_service_count"]
        ),
        "unassigned_service_count": (
            region_risk_summary["unassigned_service_count"]
        ),
        "potential_single_points_of_failure": len(exposed_services),
        "highest_exposure_score": (
            assessments[0]["resilience_exposure_score"]
            if assessments
            else 0
        ),
        "average_region_priority_score": (
            region_risk_summary["average_region_priority_score"]
        ),
        "highest_priority_region": (
            region_risk_summary["highest_risk_region"]
        ),
        "regional_priority_assessments": (
            region_risk_summary["regional_priority_assessments"]
        ),
        "priority_level_counts": (
            region_risk_summary["priority_level_counts"]
        ),
        "regions": region_risk_summary["regions"],
        "region_risk_summary": region_risk_summary,
        "service_assessments": assessments,
        "assessment_basis": (
            "Tenant service inventory, configured dependency relationships, "
            "and manually maintained region assignments"
        ),
        "assessment_limitations": [
            "Scores are heuristic indicators, not measured production reliability metrics.",
            "The assessment does not inspect live infrastructure or verify redundancy and backup health.",
            "Potential single points of failure require architectural validation.",
            "Region assignments and region status values are manually configured metadata, not live infrastructure telemetry.",
            "A region assignment does not prove that cross-region failover capacity or replication is available.",
            "Regional risk density is a concentration indicator derived from configured service exposure scores, not a regional failure probability.",
            "Regional priority is a decision-support heuristic and does not authorize automatic failover.",
        ],
        "status": "assessment_generated",
    }
