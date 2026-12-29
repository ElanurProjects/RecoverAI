
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DisasterSchema(BaseModel):
    model_config = ConfigDict(extra="allow")


# ---------------------------------------------------------
# REQUEST SCHEMAS
# ---------------------------------------------------------

class DisasterSimulationRequest(DisasterSchema):
    failed_services: list[str] = Field(
        min_length=1,
        max_length=50,
        description="Tenant-owned services initially treated as failed.",
    )


class RegionalOutageRequest(DisasterSchema):
    region_id: UUID = Field(
        description="Tenant-owned region treated as unavailable.",
    )


class DisasterScenarioDefinition(DisasterSchema):
    name: str = Field(
        min_length=1,
        max_length=100,
    )

    failed_services: list[str] | None = Field(
        default=None,
        min_length=1,
        max_length=50,
    )

    region_id: UUID | None = None


class DisasterScenarioComparisonRequest(DisasterSchema):
    scenarios: list[DisasterScenarioDefinition] = Field(
        min_length=2,
        max_length=10,
    )


# ---------------------------------------------------------
# COMMON RESULT SCHEMAS
# ---------------------------------------------------------

class FailedRegionDetails(DisasterSchema):
    id: str | None = None
    name: str | None = None
    code: str | None = None
    cloud_provider: str | None = None
    location: str | None = None
    configured_status: str | None = None
    recovery_mode: str | None = None


class DisasterSimulationResponse(DisasterSchema):
    scenario: str | None = None
    status: str | None = None
    message: str | None = None

    failed_services: list[str] = Field(default_factory=list)
    affected_services: list[str] = Field(default_factory=list)
    affected_count: int = 0

    impact_details: list[dict[str, Any]] = Field(default_factory=list)
    aggregated_impact: list[dict[str, Any]] = Field(default_factory=list)
    affected_service_details: list[dict[str, Any]] = Field(
        default_factory=list
    )

    impacted_regions: list[dict[str, Any]] = Field(default_factory=list)
    impacted_region_count: int = 0
    region_impact_summary: dict[str, Any] = Field(default_factory=dict)

    region_count_in_tenant_inventory: int | None = None
    service_count_in_tenant_inventory: int | None = None

    recovery_sequence: list[dict[str, Any]] = Field(default_factory=list)
    total_recovery_steps: int = 0

    cycle_detected: bool = False
    blocked_services: list[str] = Field(default_factory=list)

    execution_mode: str | None = None
    infrastructure_modified: bool = False
    failover_executed: bool = False
    recovery_executed: bool = False

    analysis_basis: str | None = None
    priority_method: str | None = None
    target_pressure_method: str | None = None
    target_pressure_basis: str | None = None

    target_pressure_is_measured_performance: bool | None = None
    priority_is_execution_authority: bool | None = None


# ---------------------------------------------------------
# REGIONAL OUTAGE RESULT
# ---------------------------------------------------------

class RegionalOutageResponse(DisasterSimulationResponse):
    region_id: str | None = None
    region_name: str | None = None
    failed_region: FailedRegionDetails | None = None

    region_service_count: int | None = None
    regional_failed_services: list[str] = Field(default_factory=list)

    cross_region_affected_services: list[str] = Field(
        default_factory=list
    )
    cross_region_affected_count: int = 0

    unassigned_affected_services: list[str] = Field(
        default_factory=list
    )

    tenant_region_count: int | None = None
    tenant_service_count: int | None = None

    alternate_region_capacity_verified: bool = False
    replication_health_verified: bool = False


# ---------------------------------------------------------
# SCENARIO COMPARISON RESULT
# ---------------------------------------------------------

class ScenarioResult(DisasterSchema):
    name: str
    scenario_type: str | None = None
    failed_services: list[str] = Field(default_factory=list)
    region_id: str | None = None

    status: str
    error: str | None = None

    metrics: dict[str, Any] | None = None
    simulation: dict[str, Any] | None = None


class ScenarioComparisonResponse(DisasterSchema):
    tenant_id: str | None = None
    status: str | None = None
    execution_mode: str | None = None

    scenario_results: list[ScenarioResult] = Field(
        default_factory=list
    )

    comparison: dict[str, Any] = Field(default_factory=dict)

    infrastructure_modified: bool = False
    failover_executed: bool = False
    recovery_executed: bool = False
