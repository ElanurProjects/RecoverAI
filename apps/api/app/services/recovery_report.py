
from datetime import datetime, timezone
from uuid import uuid4

from app.services.incident_service import get_incident
from app.services.risk_engine import assess_risk
from app.services.recovery_planner import create_recovery_plan


def generate_incident_recovery_report(
    db,
    tenant_id: str,
    incident_id,
    failed_service: str,
):
    incident = get_incident(db, incident_id, tenant_id)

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
        "recovery_plan": plan,
        "scope_and_limitations": [
            "This report is generated from the tenant-scoped RecoverAI incident and service inventory.",
            "Risk scores and recovery priorities are calculated using prototype rules and configured values.",
            "No live infrastructure or external monitoring platform was inspected.",
            "The recovery plan is advisory and does not execute infrastructure changes.",
            "Authorized engineers must validate the recommendations before operational use.",
        ],
        "status": "report_generated",
        "execution_mode": "recommendation_only",
    }
