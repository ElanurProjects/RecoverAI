
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.auth import get_current_user
from app.domain.models import User
from app.services.incident_service import get_incident
from app.services.risk_engine import assess_risk
from app.services.recovery_engine import generate_recovery_recommendations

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

    return generate_recovery_recommendations(
        incident,
        risk_assessment,
    )
