
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class RecoverySchema(BaseModel):
    model_config = ConfigDict(extra="allow")


class RecoveryRegion(RecoverySchema):
    id: str | None = None
    name: str | None = None
    code: str | None = None
    cloud_provider: str | None = None
    location: str | None = None
    status: str | None = None
    recovery_mode: str | None = None

    region_priority_score: float | None = Field(
        default=None, ge=0, le=100
    )
    region_priority_level: str | None = None
    region_priority_rank: int | None = Field(default=None, ge=1)
    region_priority_components: dict[str, float] = Field(
        default_factory=dict
    )
    region_priority_reasons: list[str] = Field(default_factory=list)


class RecoveryServiceAssessment(RecoverySchema):
    service: str
    incident_risk_score: float | None = None
    service_risk_score: float | None = None
    service_risk_level: str | None = None
    criticality_score: float | None = None

    rto_minutes: int | None = Field(default=None, ge=0)
    rpo_minutes: int | None = Field(default=None, ge=0)
    rto_urgency: float | None = None
    rpo_urgency: float | None = None

    target_pressure_score: float | None = Field(
        default=None, ge=0, le=100
    )
    target_pressure_level: str | None = None
    target_pressure_method: str | None = None

    priority_score: float | None = None
    base_priority_score: float | None = None
    regional_priority_contribution: float | None = None
    regional_priority_applied: bool = False
    priority_method: str | None = None

    dependency_depth: int | None = Field(default=None, ge=0)
    impact_level: str | None = None

    region: RecoveryRegion | None = None
    region_id: str | None = None
    region_name: str | None = None
    region_code: str | None = None
    region_status: str | None = None
    region_recovery_mode: str | None = None
    region_assignment_status: str | None = None

    region_priority_score: float | None = Field(
        default=None, ge=0, le=100
    )
    region_priority_level: str | None = None
    region_priority_rank: int | None = Field(default=None, ge=1)
    region_priority_components: dict[str, float] = Field(
        default_factory=dict
    )
    region_priority_reasons: list[str] = Field(default_factory=list)


class RecoveryStep(RecoveryServiceAssessment):
    step: int = Field(ge=1)
    priority: int | None = None
    action: str
    reason: str


class RecoveryRegionalSummary(RecoverySchema):
    region_count: int = 0
    assigned_service_count: int = 0
    unassigned_service_count: int = 0
    unassigned_services: list[str] = Field(default_factory=list)
    regions: list[RecoveryRegion] = Field(default_factory=list)
    capacity_verified: bool = False
    failover_verified: bool = False
    summary_basis: str | None = None


class RecoveryRegionalPrioritySummary(RecoverySchema):
    assessment_count: int = 0
    average_region_priority_score: float | None = None
    highest_region_priority_score: float | None = None
    highest_priority_region: RecoveryRegion | None = None
    priority_level_counts: dict[str, int] = Field(default_factory=dict)
    regional_priority_assessments: list[dict[str, Any]] = Field(
        default_factory=list
    )
    method: str | None = None
    available: bool = False
    basis: str | None = None
    operational_readiness_verified: bool = False


class RecoveryTargetPressureSummary(RecoverySchema):
    assessment_count: int = 0
    average_target_pressure_score: float | None = None
    highest_target_pressure_score: float | None = None
    high_pressure_service_count: int = 0
    elevated_pressure_service_count: int = 0
    method: str | None = None
    basis: str | None = None


class RecoveryOrdering(RecoverySchema):
    method: str | None = None
    cycle_detected: bool = False
    blocked_services: list[str] = Field(default_factory=list)
    status: str | None = None
    priority_is_advisory: bool = True


class RecoveryTimePrediction(RecoverySchema):
    available: bool = False
    status: str = "unavailable"
    estimated_minutes: int | None = Field(default=None, ge=0)
    lower_bound_minutes: int | None = Field(default=None, ge=0)
    upper_bound_minutes: int | None = Field(default=None, ge=0)
    service_count: int = 0
    confidence: str = "unavailable"
    metadata_coverage_percent: float | None = Field(
        default=None, ge=0, le=100
    )
    method: str | None = None
    basis: str | None = None
    aggregation: str | None = None
    step_estimates: list[dict[str, Any]] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)

class IncidentRecoveryReportResponse(RecoverySchema):
    report_title: str
    report_id: str
    generated_at: str
    tenant_id: str

    incident: dict[str, Any]
    risk_assessment: dict[str, Any]

    service_risk_assessments: list[RecoveryServiceAssessment] = Field(
        default_factory=list
    )
    service_risk_assessment_count: int = 0

    target_pressure_summary: RecoveryTargetPressureSummary = Field(
        default_factory=RecoveryTargetPressureSummary
    )
    target_pressure_method: str | None = None

    region_summary: RecoveryRegionalSummary = Field(
        default_factory=RecoveryRegionalSummary
    )
    regional_priority_summary: RecoveryRegionalPrioritySummary = Field(
        default_factory=RecoveryRegionalPrioritySummary
    )
    regional_priority_method: str | None = None

    recovery_plan: dict[str, Any]
    recovery_ordering: RecoveryOrdering
    recovery_time_prediction: RecoveryTimePrediction = Field(
        default_factory=RecoveryTimePrediction
    )

    risk_method: str | None = None
    priority_method: str | None = None
    ordering_method: str | None = None

    scope_and_limitations: list[str] = Field(default_factory=list)
    status: str
    execution_mode: str = "recommendation_only"
    infrastructure_modified: bool = False
    failover_executed: bool = False
    recovery_executed: bool = False

