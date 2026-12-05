from app.domain.schemas import Severity


def generate_recovery_recommendations(incident, risk_assessment: dict) -> dict:
    recommendations = []

    severity = incident.severity
    affected_services = set(incident.affected_services)
    risk_level = risk_assessment["risk_level"]

    # Step 1: Assess the incident severity
    if severity == Severity.CRITICAL:
        recommendations.append({
            "priority": "critical",
            "action": "Verify the primary system outage",
            "description": (
                "Immediately investigate the primary system and "
                "confirm the scope of the outage."
            ),
        })

    # Step 2: Database recovery
    if any("database" in service.lower() or "postgres" in service.lower()
           for service in affected_services):
        recommendations.append({
            "priority": "critical",
            "action": "Validate database backup availability",
            "description": (
                "Identify the latest successful backup and verify "
                "that it is suitable for recovery."
            ),
        })

        recommendations.append({
            "priority": "high",
            "action": "Check database replication status",
            "description": (
                "Inspect standby database health and replication lag "
                "before considering failover."
            ),
        })

    # Step 3: High risk response
    if risk_level in {"critical", "high"}:
        recommendations.append({
            "priority": "high",
            "action": "Prepare a controlled failover",
            "description": (
                "Evaluate the standby environment and request "
                "authorized operator approval before failover."
            ),
        })

    # Step 4: Validate affected services
    recommendations.append({
        "priority": "medium",
        "action": "Validate affected services",
        "description": (
            "After recovery, verify that all affected services "
            "are healthy and responding correctly."
        ),
    })

    return {
        "incident_id": str(incident.id),
        "risk_score": risk_assessment["risk_score"],
        "risk_level": risk_level,
        "recommendation_count": len(recommendations),
        "recommendations": recommendations,
        "execution_mode": "recommendation_only",
    }
