
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class RecoveryValidationSchema(BaseModel):
    model_config = ConfigDict(extra="allow")


class RecoveryValidationCheck(RecoveryValidationSchema):
    check_id: str
    status: Literal["passed", "warning", "blocked"]
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class RecoveryPlanValidation(RecoveryValidationSchema):
    method: str
    status: Literal["passed", "passed_with_warnings", "blocked"]
    valid: bool

    check_count: int = Field(default=0, ge=0)
    passed_count: int = Field(default=0, ge=0)
    warning_count: int = Field(default=0, ge=0)
    blocked_count: int = Field(default=0, ge=0)

    checks: list[RecoveryValidationCheck] = Field(
        default_factory=list
    )

    backup_integrity_verified: bool = False
    replication_health_verified: bool = False
    operational_readiness_verified: bool = False

    failover_executed: bool = False
    recovery_executed: bool = False

    basis: str | None = None
    limitations: list[str] = Field(default_factory=list)
