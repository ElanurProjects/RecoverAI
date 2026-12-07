
from app.domain.schemas import Severity


def generate_recovery_recommendations(
    incident,
    risk_assessment: dict,
    service_risk_assessments: list | None = None,
) -> dict:
    """
    Generate incident-level recovery recommendations.

    Optional service risk assessments can be included without
    changing the existing incident recommendation behavior.
    """

    recommendations = []

    severity = incident.severity
    affected_services = set(incident.affected_services or [])
    risk_level = risk_assessment["risk_level"]

    if severity == Severity.CRITICAL:
        recommendations.append({
            "priority": "critical",
            "action": "Verify the primary system outage",
            "description": (
                "Inspect the primary system immediately and "
                "verify the scope of the outage."
            ),
        })

    if any(
        "database" in service.lower()
        or "postgres" in service.lower()
        for service in affected_services
    ):
        recommendations.append({
            "priority": "critical",
            "action": "Verify database backup availability",
            "description": (
                "Identify the latest successful backup and "
                "verify that it is suitable for recovery."
            ),
        })

        recommendations.append({
            "priority": "high",
            "action": "Check database replication status",
            "description": (
                "Review the health of the standby database and replication lag "
                "before evaluating failover."
            ),
        })

    if risk_level in {"critical", "high"}:
        recommendations.append({
            "priority": "high",
            "action": "Prepare for controlled failover",
            "description": (
                "Assess the standby environment and obtain approval "
                "from an authorized operator before failover."
            ),
        })

    recommendations.append({
        "priority": "medium",
        "action": "Verify affected services",
        "description": (
            "After recovery, verify that all affected services "
            "are healthy and responding correctly."
        ),
    })

    result = {
        "incident_id": str(incident.id),
        "risk_score": risk_assessment["risk_score"],
        "risk_level": risk_level,
        "recommendation_count": len(recommendations),
        "recommendations": recommendations,
        "execution_mode": "recommendation_only",
    }

    if service_risk_assessments is not None:
        result["service_risk_assessments"] = service_risk_assessments

    return result
