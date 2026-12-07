
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


def reject_null_fields(model: BaseModel, field_names: set[str]) -> BaseModel:
    for field_name in field_names:
        if (
            field_name in model.model_fields_set
            and getattr(model, field_name) is None
        ):
            raise ValueError(f"{field_name} cannot be null")
    return model


class ORMResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class SiteCreate(StrictRequest):
    name: str = Field(min_length=2, max_length=150)
    code: str = Field(min_length=2, max_length=80)
    description: str | None = Field(default=None, max_length=1000)
    environment: str = Field(default="production", min_length=2, max_length=50)
    status: Literal["active", "degraded", "unavailable", "inactive", "recovering"] = "active"
    region_id: UUID | None = None
    rto_minutes: int = Field(default=60, gt=0)
    rpo_minutes: int = Field(default=15, ge=0)
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class SiteUpdate(StrictRequest):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    code: str | None = Field(default=None, min_length=2, max_length=80)
    description: str | None = Field(default=None, max_length=1000)
    environment: str | None = Field(default=None, min_length=2, max_length=50)
    status: Literal["active", "degraded", "unavailable", "inactive", "recovering"] | None = None
    region_id: UUID | None = None
    rto_minutes: int | None = Field(default=None, gt=0)
    rpo_minutes: int | None = Field(default=None, ge=0)
    metadata_json: dict[str, Any] | None = None

    @model_validator(mode="after")
    def validate_required_fields(self):
        return reject_null_fields(
            self,
            {"name", "code", "environment", "status", "rto_minutes", "rpo_minutes", "metadata_json"},
        )


class SiteResponse(ORMResponse):
    id: UUID
    tenant_id: str
    name: str
    code: str
    description: str | None
    environment: str
    status: str
    region_id: UUID | None
    rto_minutes: int
    rpo_minutes: int
    metadata_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class ProductInstanceCreate(StrictRequest):
    site_id: UUID
    service_id: UUID | None = None
    region_id: UUID | None = None
    product_key: str = Field(min_length=2, max_length=80)
    product_name: str = Field(min_length=2, max_length=150)
    vendor: str | None = Field(default=None, max_length=100)
    version: str | None = Field(default=None, max_length=80)
    environment: str = Field(default="production", min_length=2, max_length=50)
    status: Literal["operational", "degraded", "unavailable", "inactive", "recovering"] = "operational"
    criticality_score: int = Field(default=50, ge=0, le=100)
    rto_minutes: int = Field(default=60, gt=0)
    rpo_minutes: int = Field(default=15, ge=0)
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class ProductInstanceUpdate(StrictRequest):
    site_id: UUID | None = None
    service_id: UUID | None = None
    region_id: UUID | None = None
    product_key: str | None = Field(default=None, min_length=2, max_length=80)
    product_name: str | None = Field(default=None, min_length=2, max_length=150)
    vendor: str | None = Field(default=None, max_length=100)
    version: str | None = Field(default=None, max_length=80)
    environment: str | None = Field(default=None, min_length=2, max_length=50)
    status: Literal["operational", "degraded", "unavailable", "inactive", "recovering"] | None = None
    criticality_score: int | None = Field(default=None, ge=0, le=100)
    rto_minutes: int | None = Field(default=None, gt=0)
    rpo_minutes: int | None = Field(default=None, ge=0)
    metadata_json: dict[str, Any] | None = None

    @model_validator(mode="after")
    def validate_required_fields(self):
        return reject_null_fields(
            self,
            {
                "site_id",
                "product_key",
                "product_name",
                "environment",
                "status",
                "criticality_score",
                "rto_minutes",
                "rpo_minutes",
                "metadata_json",
            },
        )


class ProductInstanceResponse(ORMResponse):
    id: UUID
    tenant_id: str
    site_id: UUID
    service_id: UUID | None
    region_id: UUID | None
    product_key: str
    product_name: str
    vendor: str | None
    version: str | None
    environment: str
    status: str
    criticality_score: int
    rto_minutes: int
    rpo_minutes: int
    metadata_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class DataDomainCreate(StrictRequest):
    site_id: UUID
    product_instance_id: UUID | None = None
    name: str = Field(min_length=2, max_length=150)
    code: str = Field(min_length=2, max_length=80)
    description: str | None = Field(default=None, max_length=1000)
    data_type: str | None = Field(default=None, max_length=80)
    classification: Literal["public", "internal", "confidential", "restricted"] = "internal"
    status: Literal["available", "degraded", "unavailable", "restoring", "archived"] = "available"
    backup_required: bool = True
    replication_required: bool = False
    rto_minutes: int = Field(default=60, gt=0)
    rpo_minutes: int = Field(default=15, ge=0)
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class DataDomainUpdate(StrictRequest):
    site_id: UUID | None = None
    product_instance_id: UUID | None = None
    name: str | None = Field(default=None, min_length=2, max_length=150)
    code: str | None = Field(default=None, min_length=2, max_length=80)
    description: str | None = Field(default=None, max_length=1000)
    data_type: str | None = Field(default=None, max_length=80)
    classification: Literal["public", "internal", "confidential", "restricted"] | None = None
    status: Literal["available", "degraded", "unavailable", "restoring", "archived"] | None = None
    backup_required: bool | None = None
    replication_required: bool | None = None
    rto_minutes: int | None = Field(default=None, gt=0)
    rpo_minutes: int | None = Field(default=None, ge=0)
    metadata_json: dict[str, Any] | None = None

    @model_validator(mode="after")
    def validate_required_fields(self):
        return reject_null_fields(
            self,
            {
                "site_id",
                "name",
                "code",
                "classification",
                "status",
                "backup_required",
                "replication_required",
                "rto_minutes",
                "rpo_minutes",
                "metadata_json",
            },
        )


class DataDomainResponse(ORMResponse):
    id: UUID
    tenant_id: str
    site_id: UUID
    product_instance_id: UUID | None
    name: str
    code: str
    description: str | None
    data_type: str | None
    classification: str
    status: str
    backup_required: bool
    replication_required: bool
    rto_minutes: int
    rpo_minutes: int
    metadata_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class ProductDependencyCreate(StrictRequest):
    dependency_product_id: UUID
    dependent_product_id: UUID
    dependency_type: Literal["required", "optional", "data", "identity", "integration"] = "required"
    description: str | None = Field(default=None, max_length=500)


class ProductDependencyResponse(ORMResponse):
    id: UUID
    tenant_id: str
    dependency_product_id: UUID
    dependent_product_id: UUID
    dependency_type: str
    description: str | None
    created_at: datetime


class DataDomainDependencyCreate(StrictRequest):
    dependency_data_domain_id: UUID
    dependent_data_domain_id: UUID
    dependency_type: Literal["required", "optional", "consistency", "replication"] = "required"
    description: str | None = Field(default=None, max_length=500)


class DataDomainDependencyResponse(ORMResponse):
    id: UUID
    tenant_id: str
    dependency_data_domain_id: UUID
    dependent_data_domain_id: UUID
    dependency_type: str
    description: str | None
    created_at: datetime
