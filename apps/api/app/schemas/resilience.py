
from pydantic import BaseModel, ConfigDict, Field


class ResilienceSchema(BaseModel):
    model_config = ConfigDict(extra="allow")


class RegionDetails(ResilienceSchema):
    id: str
    name: str
    code: str
    cloud_provider: str | None = None
    location: str | None = None
    status: str
    recovery_mode: str


class RegionServiceAssessment(ResilienceSchema):
    service: str
    resilience_exposure_score: float = Field(ge=0, le=100)
    exposure_level: str


class RegionRiskAssessment(ResilienceSchema):
    id: str
    name: str
    code: str
    cloud_provider: str | None = None
    location: str | None = None
    status: str
    recovery_mode: str

    assigned_service_count: int = 0
    critical_exposure_service_count: int = 0
    high_exposure_service_count: int = 0
    moderate_exposure_service_count: int = 0

    average_exposure_score: float = 0
    highest_exposure_score: float = 0
    risk_density_score: float = 0
    risk_level: str = "not_assessed"

    region_priority_score: float = Field(default=0, ge=0, le=100)
    region_priority_level: str = "not_assessed"
    region_priority_rank: int | None = None
    region_priority_components: dict[str, float] = Field(
        default_factory=dict
    )
    region_priority_reasons: list[str] = Field(
        default_factory=list
    )

    services: list[RegionServiceAssessment] = Field(
        default_factory=list
    )


class UnassignedServiceAssessment(ResilienceSchema):
    service: str | None = None
    resilience_exposure_score: float = 0
    exposure_level: str = "not_assessed"


class RegionPriorityMethod(ResilienceSchema):
    weights: dict[str, float] = Field(default_factory=dict)
    region_status_scores: dict[str, float] = Field(
        default_factory=dict
    )
    recovery_mode_scores: dict[str, float] = Field(
        default_factory=dict
    )
    description: str = ""


class RegionRiskSummary(ResilienceSchema):
    region_count: int = 0
    assessed_region_count: int = 0
    assigned_service_count: int = 0
    unassigned_service_count: int = 0

    critical_exposure_service_count: int = 0
    high_exposure_service_count: int = 0
    moderate_exposure_service_count: int = 0

    average_region_priority_score: float = 0
    highest_risk_region: RegionRiskAssessment | None = None

    priority_level_counts: dict[str, int] = Field(
        default_factory=dict
    )
    regions: list[RegionRiskAssessment] = Field(
        default_factory=list
    )
    regional_priority_assessments: list[RegionRiskAssessment] = Field(
        default_factory=list
    )
    unassigned_services: list[UnassignedServiceAssessment] = Field(
        default_factory=list
    )

    priority_method: RegionPriorityMethod | None = None
    method: str = ""
    limitations: list[str] = Field(default_factory=list)


class ImpactedServiceAssessment(ResilienceSchema):
    service: str
    dependency_depth: int = 0
    impact_level: str = "unknown"


class ServiceResilienceAssessment(ResilienceSchema):
    service: str
    environment: str | None = None
    operational_status: str | None = None

    criticality_score: float = 0
    rto_minutes: int | None = None
    rpo_minutes: int | None = None

    region: RegionDetails | None = None
    region_assignment_status: str = "unknown"

    direct_dependents: int = 0
    dependent_services: list[str] = Field(
        default_factory=list
    )
    downstream_impact_count: int = 0

    resilience_exposure_score: float = Field(ge=0, le=100)
    exposure_level: str = "not_assessed"
    potential_single_point_of_failure: bool = False

    impacted_services: list[ImpactedServiceAssessment] = Field(
        default_factory=list
    )
    recommendations: list[str] = Field(
        default_factory=list
    )
    assessment_basis: str = ""
    assessment_limitations: list[str] = Field(
        default_factory=list
    )
    status: str = "assessment_generated"


class PlatformResilienceAssessment(ResilienceSchema):
    platform: str
    tenant_id: str

    service_count: int = 0
    dependency_count: int = 0
    region_count: int = 0
    assigned_service_count: int = 0
    unassigned_service_count: int = 0

    potential_single_points_of_failure: int = 0
    highest_exposure_score: float = 0

    average_region_priority_score: float = 0
    highest_priority_region: RegionRiskAssessment | None = None

    regional_priority_assessments: list[RegionRiskAssessment] = Field(
        default_factory=list
    )
    priority_level_counts: dict[str, int] = Field(
        default_factory=dict
    )

    regions: list[RegionRiskAssessment] = Field(
        default_factory=list
    )
    region_risk_summary: RegionRiskSummary = Field(
        default_factory=RegionRiskSummary
    )

    service_assessments: list[ServiceResilienceAssessment] = Field(
        default_factory=list
    )

    assessment_basis: str = ""
    assessment_limitations: list[str] = Field(
        default_factory=list
    )
    status: str = "assessment_generated"
