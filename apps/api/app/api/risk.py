
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.auth import get_current_user
from app.domain.models import Region, Service, User
from app.services.incident_service import get_incident
from app.services.risk_engine import assess_risk


router = APIRouter(
    prefix="/incidents",
    tags=["Risk Intelligence"],
)


@router.get("/{incident_id}/risk")
def get_incident_risk(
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

    tenant_services = (
        db.query(Service)
        .filter(Service.tenant_id == current_user.tenant_id)
        .all()
    )

    tenant_regions = (
        db.query(Region)
        .filter(Region.tenant_id == current_user.tenant_id)
        .all()
    )

    return assess_risk(
        incident=incident,
        services=tenant_services,
        regions=tenant_regions,
    )
