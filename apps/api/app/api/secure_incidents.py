
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.auth import get_current_user
from app.domain.models import AuditLog, Incident, User
from app.domain.schemas import IncidentStatusUpdate
from app.services.incident_service import transition_incident_status


router = APIRouter(
    prefix="/incidents",
    tags=["Secure Incident Management"],
)


class IncidentCreateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5, max_length=2000)
    severity: str = Field(pattern="^(low|medium|high|critical)$")
    affected_services: list[str] = Field(min_length=1)
    rto_minutes: int = Field(gt=0)
    rpo_minutes: int = Field(ge=0)


class IncidentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: str
    title: str
    description: str
    severity: str
    status: str
    affected_services: list[str]
    rto_minutes: int
    rpo_minutes: int
    created_at: datetime


@router.post(
    "",
    response_model=IncidentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_incident(
    request: IncidentCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    incident = Incident(
        tenant_id=current_user.tenant_id,
        title=request.title.strip(),
        description=request.description.strip(),
        severity=request.severity,
        status="detected",
        affected_services=[
            service.strip()
            for service in request.affected_services
            if service.strip()
        ],
        rto_minutes=request.rto_minutes,
        rpo_minutes=request.rpo_minutes,
    )

    if not incident.title or not incident.description:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Incident title and description cannot be empty.",
        )

    if not incident.affected_services:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one affected service is required.",
        )

    try:
        db.add(incident)
        db.flush()

        audit_entry = AuditLog(
            user_id=current_user.id,
            tenant_id=current_user.tenant_id,
            action="incident.created",
            resource_type="incident",
            resource_id=str(incident.id),
            details={
                "severity": incident.severity,
                "title": incident.title,
                "status": incident.status,
            },
        )

        db.add(audit_entry)
        db.commit()
        db.refresh(incident)

        return incident

    except Exception:
        db.rollback()
        raise


@router.patch(
    "/{incident_id}/status",
    response_model=IncidentResponse,
)
def update_incident_status(
    incident_id: UUID,
    request: IncidentStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    statement = (
        select(Incident)
        .where(
            Incident.id == incident_id,
            Incident.tenant_id == current_user.tenant_id,
        )
        .with_for_update()
    )

    incident = db.execute(statement).scalar_one_or_none()

    if incident is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Incident not found.",
        )

    try:
        previous_status, changed = transition_incident_status(
            incident=incident,
            new_status=request.status,
        )

        if not changed:
            return incident

        audit_entry = AuditLog(
            user_id=current_user.id,
            tenant_id=current_user.tenant_id,
            action="incident.status_changed",
            resource_type="incident",
            resource_id=str(incident.id),
            details={
                "previous_status": previous_status,
                "new_status": incident.status,
                "incident_title": incident.title,
            },
        )

        db.add(audit_entry)
        db.commit()
        db.refresh(incident)

        return incident

    except ValueError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except Exception:
        db.rollback()
        raise


@router.get("", response_model=list[IncidentResponse])
def list_incidents(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    statement = (
        select(Incident)
        .where(Incident.tenant_id == current_user.tenant_id)
        .order_by(Incident.created_at.desc())
    )

    return db.execute(statement).scalars().all()


@router.get("/{incident_id}", response_model=IncidentResponse)
def get_incident(
    incident_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    statement = select(Incident).where(
        Incident.id == incident_id,
        Incident.tenant_id == current_user.tenant_id,
    )

    incident = db.execute(statement).scalar_one_or_none()

    if incident is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Incident not found.",
        )

    return incident
