from datetime import datetime, timezone
from uuid import UUID, uuid4

from app.domain.schemas import (
    IncidentCreate,
    IncidentResponse,
    IncidentStatus,
)

_incidents: dict[UUID, IncidentResponse] = {}


def create_incident(data: IncidentCreate) -> IncidentResponse:
    incident = IncidentResponse(
        id=uuid4(),
        tenant_id=data.tenant_id,
        title=data.title,
        description=data.description,
        severity=data.severity,
        status=IncidentStatus.DETECTED,
        affected_services=data.affected_services,
        rto_minutes=data.rto_minutes,
        rpo_minutes=data.rpo_minutes,
        created_at=datetime.now(timezone.utc),
    )

    _incidents[incident.id] = incident
    return incident


def list_incidents(tenant_id: str) -> list[IncidentResponse]:
    return [
        incident
        for incident in _incidents.values()
        if incident.tenant_id == tenant_id
    ]


def get_incident(
    incident_id: UUID,
    tenant_id: str,
) -> IncidentResponse | None:
    incident = _incidents.get(incident_id)

    if incident is None or incident.tenant_id != tenant_id:
        return None

    return incident
