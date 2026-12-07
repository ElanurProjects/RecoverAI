
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class RegionalGovernanceSchema(BaseModel):
    model_config = ConfigDict(extra="allow")


class RegionalRecoveryDecisionRequest(RegionalGovernanceSchema):
    action: Literal["failover", "failback"]
    source_region_id: str = Field(min_length=1)
    target_region_id: str = Field(min_length=1)
    affected_service_ids: list[str] = Field(min_length=1)
    evidence: dict[str, Any] = Field(default_factory=dict)
    approvals: dict[str, bool] = Field(default_factory=dict)


class GovernanceRegionSummary(RegionalGovernanceSchema):
    id: str | None = None
    name: str | None = None
    status: str = "unknown"
    recovery_mode: str | None = None


class GovernanceEvidenceItem(RegionalGovernanceSchema):
    key: str
    confirmed: bool
    status: str


class GovernanceApprovalItem(RegionalGovernanceSchema):
    key: str
    approved: bool
    status: str


class RegionalRecoveryDecisionResponse(RegionalGovernanceSchema):
    governance_method: str
    action: Literal["failover", "failback"]
    decision_status: Literal["blocked", "eligible_for_human_review"]
    summary: str
    source_region: GovernanceRegionSummary
    target_region: GovernanceRegionSummary
    affected_service_count: int
    evidence_checklist: list[GovernanceEvidenceItem]
    approval_checklist: list[GovernanceApprovalItem]
    blockers: list[str]
    warnings: list[str]
    operational_readiness_verified: bool = False
    evidence_independently_verified: bool = False
    human_review_required: bool = True
    infrastructure_execution_available: bool = False
    execution_authorized: bool = False
    failover_executed: bool = False
    failback_executed: bool = False
    infrastructure_modified: bool = False
    limitations: list[str] = Field(default_factory=list)
