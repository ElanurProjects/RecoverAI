from datetime import datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field


class Severity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class IncidentStatus(str, Enum):
    DETECTED = "detected"
    INVESTIGATING = "investigating"
    RECOVERY_IN_PROGRESS = "recovery_in_progress"
    RESOLVED = "resolved"


class IncidentCreate(BaseModel):
    tenant_id: str = Field(min_length=3, max_length=100)
    title: str = Field(min_length=5, max_length=200)
    description: str = Field(min_length=10, max_length=2000)
    severity: Severity
    affected_services: list[str] = Field(min_length=1)
    rto_minutes: int = Field(gt=0)
    rpo_minutes: int = Field(ge=0)


class IncidentStatusUpdate(BaseModel):
    status: IncidentStatus


class IncidentResponse(BaseModel):
    id: UUID
    tenant_id: str
    title: str
    description: str
    severity: Severity
    status: IncidentStatus
    affected_services: list[str]
    rto_minutes: int
    rpo_minutes: int
    created_at: datetime