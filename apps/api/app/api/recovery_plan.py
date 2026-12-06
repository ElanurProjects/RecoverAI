
# RecoverAI - Tenant-Aware Intelligent Recovery Planning API

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.auth import get_current_user
from app.domain.models import User
from app.services.incident_service import get_incident
from app.services.risk_engine import assess_risk
from app.services.recovery_planner import create_recovery_plan


router = APIRouter(
    prefix="/recovery",
    tags=["Intelligent Recovery Planning"],
)


@router.get("/plan/{service_name}")
def get_recovery_plan(
    service_name: str,
    risk_score: int = Query(default=50, ge=0, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Generate a tenant-specific recovery recommendation.

    The risk score can be supplied by the caller.
    Defaults to 50 when no score is provided.
    """

    result = create_recovery_plan(
        db=db,
        tenant_id=current_user.tenant_id,
        failed_service=service_name,
        risk_score=risk_score,
    )

    if result is None:
        raise HTTPException(
            status_code=404,
            detail=f"Service '{service_name}' was not found.",
        )

    return result


@router.get("/incident-plan/{incident_id}")
def get_incident_recovery_plan(
    incident_id: UUID,
    failed_service: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Generate a recovery recommendation using an existing
    tenant-owned incident and its calculated risk assessment.
    """

    incident = get_incident(
        db,
        incident_id,
        current_user.tenant_id,
    )

    if incident is None:
        raise HTTPException(
            status_code=404,
            detail="Incident not found.",
        )

    risk = assess_risk(incident)

    plan = create_recovery_plan(
        db=db,
        tenant_id=current_user.tenant_id,
        failed_service=failed_service,
        risk_score=risk["risk_score"],
    )

    if plan is None:
        raise HTTPException(
            status_code=404,
            detail=f"Service '{failed_service}' was not found.",
        )

    plan["incident_id"] = str(incident_id)
    plan["risk_assessment"] = risk

    return plan
