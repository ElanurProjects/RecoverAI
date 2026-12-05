from uuid import UUID

from sqlalchemy.orm import Session

from app.domain.models import Incident
from app.domain.schemas import (
    IncidentCreate,
    IncidentResponse,
)


def to_response(incident: Incident) -> IncidentResponse:
    return IncidentResponse(
        id=incident.id,
        tenant_id=incident.tenant_id,
        title=incident.title,
        description=incident.description,
        severity=incident.severity,
        status=incident.status,
        affected_services=incident.affected_services,
        rto_minutes=incident.rto_minutes,
        rpo_minutes=incident.rpo_minutes,
        created_at=incident.created_at,
    )


def create_incident(
    db: Session,
    data: IncidentCreate,
) -> IncidentResponse:
    incident = Incident(
        tenant_id=data.tenant_id,
        title=data.title,
        description=data.description,
        severity=data.severity.value,
        status="detected",
        affected_services=data.affected_services,
        rto_minutes=data.rto_minutes,
        rpo_minutes=data.rpo_minutes,
    )

    db.add(incident)
    db.commit()
    db.refresh(incident)

    return to_response(incident)


def list_incidents(
    db: Session,
    tenant_id: str,
) -> list[IncidentResponse]:
    incidents = (
        db.query(Incident)
        .filter(Incident.tenant_id == tenant_id)
        .order_by(Incident.created_at.desc())
        .all()
    )

    return [to_response(item) for item in incidents]


def get_incident(
    db: Session,
    incident_id: UUID,
    tenant_id: str,
) -> IncidentResponse | None:
    incident = (
        db.query(Incident)
        .filter(
            Incident.id == incident_id,
            Incident.tenant_id == tenant_id,
        )
        .first()
    )

    if incident is None:
        return None

    return to_response(incident)
