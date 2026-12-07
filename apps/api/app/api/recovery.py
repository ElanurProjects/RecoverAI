
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.auth import get_current_user
from app.domain.models import User
from app.services.incident_service import get_incident
from app.services.risk_engine import assess_risk
from app.services.recovery_engine import generate_recovery_recommendations
from app.services.recovery_planner import create_recovery_plan

router = APIRouter(
    prefix="/incidents",
    tags=["Recovery Recommendations"],
)


@router.get("/{incident_id}/recovery")
def get_recovery_recommendations(
    incident_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    incident = get_incident(
        db,
        incident_id,
        current_user.tenant_id,
    )

    if incident is None:
        raise HTTPException(
            status_code=404,
            detail="Incident not found",
        )

    risk_assessment = assess_risk(incident)

    service_risk_by_name = {}
    service_recovery_plans = []

    incident_services = incident.affected_services or []

    for service_name in incident_services:
        if not isinstance(service_name, str) or not service_name.strip():
            continue

        plan_result = create_recovery_plan(
            db=db,
            tenant_id=current_user.tenant_id,
            failed_service=service_name,
            risk_score=risk_assessment["risk_score"],
        )

        if plan_result is None:
            continue

        service_recovery_plans.append({
            "requested_service": service_name,
            "status": plan_result["status"],
            "recovery_plan": plan_result["recovery_plan"],
            "total_steps": plan_result["total_steps"],
            "cycle_detected": plan_result.get(
                "cycle_detected",
                False,
            ),
            "blocked_services": plan_result.get(
                "blocked_services",
                [],
            ),
        })

        for item in plan_result["recovery_plan"]:
            normalized_name = item["service"].strip().lower()

            existing = service_risk_by_name.get(normalized_name)

            if (
                existing is None
                or item["service_risk_score"]
                > existing["service_risk_score"]
            ):
                service_risk_by_name[normalized_name] = {
                    "service": item["service"],
                    "incident_risk_score": item["incident_risk_score"],
                    "service_risk_score": item["service_risk_score"],
                    "service_risk_level": item["service_risk_level"],
                    "criticality_score": item["criticality_score"],
                    "rto_minutes": item["rto_minutes"],
                    "rpo_minutes": item["rpo_minutes"],
                    "rto_urgency": item["rto_urgency"],
                    "rpo_urgency": item["rpo_urgency"],
                    "priority_score": item["priority_score"],
                }

    service_risk_assessments = sorted(
        service_risk_by_name.values(),
        key=lambda item: (
            -item["service_risk_score"],
            item["service"].lower(),
        ),
    )

    response = generate_recovery_recommendations(
        incident,
        risk_assessment,
        service_risk_assessments=service_risk_assessments,
    )

    response["service_recovery_plans"] = service_recovery_plans
    response["service_risk_assessment_count"] = len(
        service_risk_assessments
    )

    return response
