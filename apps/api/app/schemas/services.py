
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ServiceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    environment: str = Field(default="production", min_length=2, max_length=50)
    status: str = Field(default="operational", min_length=2, max_length=30)
    criticality_score: int = Field(default=50, ge=0, le=100)
    rto_minutes: int = Field(default=60, gt=0)
    rpo_minutes: int = Field(default=15, ge=0)


class ServiceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    environment: str | None = Field(default=None, min_length=2, max_length=50)
    status: str | None = Field(default=None, min_length=2, max_length=30)
    criticality_score: int | None = Field(default=None, ge=0, le=100)
    rto_minutes: int | None = Field(default=None, gt=0)
    rpo_minutes: int | None = Field(default=None, ge=0)


class ServiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: str
    name: str
    description: str | None
    environment: str
    status: str
    criticality_score: int
    rto_minutes: int
    rpo_minutes: int
    created_at: datetime
    updated_at: datetime


class DependencyCreate(BaseModel):
    dependency_service_id: UUID
    dependent_service_id: UUID
    description: str | None = Field(default=None, max_length=500)


class DependencyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: str
    dependency_service_id: UUID
    dependent_service_id: UUID
    description: str | None
    created_at: datetime
