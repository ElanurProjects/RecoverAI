from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.incident_service import get_incident
from app.services.risk_engine import assess_risk

router = APIRouter(prefix="/incidents", tags=["Risk Intelligence"])


@router.get("/{incident_id}/risk")
def get_incident_risk(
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

    return assess_risk(incident)
