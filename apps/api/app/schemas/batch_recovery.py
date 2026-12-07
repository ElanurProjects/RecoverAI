
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


class BatchRecoveryEvidence(BaseModel):
    backup_verified: bool = False
    replication_verified: bool = False
    capacity_verified: bool = False
    dependency_validation_passed: bool = False
    rollback_plan_verified: bool = False


class BatchRecoveryHumanApprovals(BaseModel):
    technical_owner_approved: bool = False
    business_owner_approved: bool = False
    incident_commander_approved: bool = False


class BatchRecoveryPlanRequest(BaseModel):
    site_ids: list[str] = Field(min_length=1, max_length=100)
    evidence: BatchRecoveryEvidence = Field(
        default_factory=BatchRecoveryEvidence
    )
    human_approvals: BatchRecoveryHumanApprovals = Field(
        default_factory=BatchRecoveryHumanApprovals
    )

    @field_validator("site_ids")
    @classmethod
    def validate_site_ids(cls, values):
        normalized = []
        seen = set()

        for value in values:
            try:
                site_id = str(UUID(str(value)))
            except (ValueError, TypeError, AttributeError) as exc:
                raise ValueError(
                    f"Invalid site UUID: {value}"
                ) from exc

            if site_id not in seen:
                normalized.append(site_id)
                seen.add(site_id)

        if not normalized:
            raise ValueError(
                "At least one valid site UUID is required."
            )

        return normalized


class BatchRecoverySiteSummary(BaseModel):
    site_id: str
    site_name: str
    site_code: str
    status: str
    product_count: int
    rto_minutes: int | None = None
    rpo_minutes: int | None = None


class BatchRecoveryProductStep(BaseModel):
    order: int
    product_id: str
    site_id: str
    product_key: str
    product_name: str
    status: str
    criticality_score: float | None = None
    rto_minutes: int | None = None
    rpo_minutes: int | None = None
    dependency_product_ids: list[str] = Field(
        default_factory=list
    )
    data_domain_ids: list[str] = Field(
        default_factory=list
    )


class BatchRecoveryDataDomainStep(BaseModel):
    order: int
    data_domain_id: str
    site_id: str
    product_instance_id: str | None = None
    name: str
    code: str
    status: str
    backup_required: bool
    replication_required: bool
    rto_minutes: int | None = None
    rpo_minutes: int | None = None
    dependency_data_domain_ids: list[str] = Field(
        default_factory=list
    )


class BatchRecoveryDependency(BaseModel):
    dependency_id: str
    dependent_id: str
    dependency_type: str
    dependency_in_plan: bool


class BatchRecoveryDataDomainDependency(BaseModel):
    dependency_id: str
    dependent_id: str
    dependency_type: str
    dependency_in_plan: bool


class BatchRecoveryObjectiveAssessment(BaseModel):
    product_count: int
    ordered_product_count: int
    excluded_product_count: int
    products_with_rto: int
    products_with_rpo: int
    products_missing_rto: list[str]
    products_missing_rpo: list[str]
    sites_with_rto: int
    sites_with_rpo: int
    sites_missing_rto: list[str]
    sites_missing_rpo: list[str]
    objective_configuration_complete: bool


class BatchRecoveryGovernanceAssessment(BaseModel):
    readiness_status: str
    submitted_evidence: dict[str, bool]
    evidence_not_submitted: list[str]
    submitted_human_approvals: dict[str, bool]
    approvals_pending: list[str]
    evidence_independently_verified: bool
    eligible_for_human_review: bool
    execution_authorized: bool
    governance_warnings: list[str]


class BatchRecoveryPlanResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    planning_method: str
    tenant_id: str
    selected_site_ids: list[str]

    sites: list[BatchRecoverySiteSummary]

    recovery_order: list[BatchRecoveryProductStep]
    data_domain_recovery_order: list[
        BatchRecoveryDataDomainStep
    ]

    product_dependencies: list[BatchRecoveryDependency]
    data_domain_dependencies: list[
        BatchRecoveryDataDomainDependency
    ]

    objective_assessment: BatchRecoveryObjectiveAssessment
    governance_assessment: BatchRecoveryGovernanceAssessment

    data_domain_dependency_count: int

    unresolved_external_dependency_count: int
    unresolved_external_data_domain_dependency_count: int

    cyclic_product_ids: list[str]
    blocked_product_ids: list[str]

    cyclic_data_domain_ids: list[str]
    blocked_data_domain_ids: list[str]

    warnings: list[str]

    requires_human_approval: bool = True
    execution_performed: bool = False
    infrastructure_modified: bool = False
