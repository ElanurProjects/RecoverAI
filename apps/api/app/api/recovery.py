from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.incident_service import get_incident
from app.services.risk_engine import assess_risk
from app.services.recovery_engine import generate_recovery_recommendations

router = APIRouter(prefix="/incidents", tags=["Recovery Recommendations"])


@router.get("/{incident_id}/recovery")
def get_recovery_recommendations(
    incident_id: UUID,
    tenant_id: str = Query(min_length=3, max_length=100),
    db: Session = Depends(get_db),
):
    incident = get_incident(db, incident_id, tenant_id)

    if incident is None:
        raise HTTPException(
            status_code=404,
            detail="Incident not found",
        )

    risk_assessment = assess_risk(incident)

    return generate_recovery_recommendations(
        incident,
        risk_assessment,
    )
