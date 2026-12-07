
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


RegionStatus = Literal[
    "active",
    "degraded",
    "unavailable",
    "inactive",
]

RecoveryMode = Literal[
    "active-active",
    "active-passive",
    "pilot-light",
    "backup-restore",
]


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RegionCreate(StrictRequest):
    name: str = Field(min_length=2, max_length=150)
    code: str = Field(min_length=2, max_length=50)
    cloud_provider: str | None = Field(default=None, max_length=50)
    location: str | None = Field(default=None, max_length=150)
    status: RegionStatus = "active"
    recovery_mode: RecoveryMode = "active-passive"


class RegionUpdate(StrictRequest):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    code: str | None = Field(default=None, min_length=2, max_length=50)
    cloud_provider: str | None = Field(default=None, max_length=50)
    location: str | None = Field(default=None, max_length=150)
    status: RegionStatus | None = None
    recovery_mode: RecoveryMode | None = None

    @model_validator(mode="after")
    def reject_null_required_fields(self):
        required_fields = {"name", "code", "status", "recovery_mode"}
        for field_name in required_fields:
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null")
        return self


class RegionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: str
    name: str
    code: str
    cloud_provider: str | None
    location: str | None
    status: str
    recovery_mode: str
    created_at: datetime
    updated_at: datetime
