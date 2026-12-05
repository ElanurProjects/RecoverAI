from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.domain.schemas import IncidentCreate, IncidentResponse
from app.services.incident_service import (
    create_incident,
    list_incidents,
    get_incident,
)

router = APIRouter(prefix="/incidents", tags=["Incident Management"])


@router.post(
    "",
    response_model=IncidentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_new_incident(
    data: IncidentCreate,
    db: Session = Depends(get_db),
):
    return create_incident(db, data)


@router.get("", response_model=list[IncidentResponse])
def get_all_incidents(
    tenant_id: str = Query(min_length=3, max_length=100),
    db: Session = Depends(get_db),
):
    return list_incidents(db, tenant_id)


@router.get("/{incident_id}", response_model=IncidentResponse)
def get_incident_by_id(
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

    return incident
