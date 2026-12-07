
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class RegionalArchitectureSchema(BaseModel):
    model_config = ConfigDict(extra="allow")


class RegionTopologyNode(RegionalArchitectureSchema):
    region_id: str
    region_name: str
    region_code: str | None = None
    outbound_region_dependency_count: int = 0
    inbound_region_dependency_count: int = 0
    connected_regions: list[str] = Field(default_factory=list)
    connected_region_count: int = 0
    dependency_edges: list[dict[str, Any]] = Field(
        default_factory=list
    )


class DependencyCycleAssessment(RegionalArchitectureSchema):
    cycle_detected: bool = False
    acyclic_service_count: int = 0
    service_count: int = 0
    cycle_involved_service_count: int = 0
    method: str | None = None
    interpretation: str | None = None
    runtime_validation: bool = False


class RecoveryModeAssessment(RegionalArchitectureSchema):
    region_id: str
    region_name: str
    region_code: str | None = None
    recovery_mode: str | None = None
    assessment_status: str
    description: str
    replication_verified: bool = False
    standby_readiness_verified: bool = False
    capacity_verified: bool = False
    failover_test_verified: bool = False


class ArchitecturePatternSummary(RegionalArchitectureSchema):
    declared_architecture_pattern: str
    region_count: int = 0
    recovery_mode_counts: dict[str, int] = Field(
        default_factory=dict
    )
    region_assessments: list[RecoveryModeAssessment] = Field(
        default_factory=list
    )
    architecture_verified: bool = False
    replication_verified: bool = False
    traffic_distribution_verified: bool = False
    failover_readiness_verified: bool = False
    assessment_basis: str | None = None


class RegionalArchitectureResponse(RegionalArchitectureSchema):
    tenant_id: str
    status: str
    architecture_method: str
    region_count: int = 0
    service_count: int = 0
    assigned_service_count: int = 0
    unassigned_service_count: int = 0
    dependency_count: int = 0
    cross_region_dependency_count: int = 0
    cross_region_dependency_ratio_percent: float = 0
    recovery_mode_counts: dict[str, int] = Field(
        default_factory=dict
    )
    regions: list[dict[str, Any]] = Field(default_factory=list)
    region_topology: list[RegionTopologyNode] = Field(
        default_factory=list
    )
    dependency_edges: list[dict[str, Any]] = Field(
        default_factory=list
    )
    cross_region_dependencies: list[dict[str, Any]] = Field(
        default_factory=list
    )
    region_failure_scenarios: list[dict[str, Any]] = Field(
        default_factory=list
    )
    dependency_cycle_assessment: DependencyCycleAssessment = Field(
        default_factory=DependencyCycleAssessment
    )
    critical_dependency_hubs: list[dict[str, Any]] = Field(
        default_factory=list
    )
    architecture_pattern_summary: ArchitecturePatternSummary = Field(
        default_factory=lambda: ArchitecturePatternSummary(
            declared_architecture_pattern="not_assessed"
        )
    )
    unassigned_services: list[dict[str, Any]] = Field(
        default_factory=list
    )
    limitations: list[str] = Field(default_factory=list)
    execution_mode: str = "analysis_only"
    infrastructure_modified: bool = False
    failover_executed: bool = False
    recovery_executed: bool = False
    failback_executed: bool = False
