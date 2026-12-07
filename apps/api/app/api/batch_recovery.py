
import logging
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.database import get_db
from app.domain.models import AuditLog
from app.schemas.batch_recovery import (
    BatchRecoveryPlanRequest,
    BatchRecoveryPlanResponse,
)
from app.services.batch_recovery_planner import (
    build_batch_recovery_plan,
)
from app.services.batch_recovery_governance import (
    assess_batch_recovery_governance,
)


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/recovery-inventory",
    tags=["Batch Recovery Planning"],
)


def _build_audit_details(plan: dict) -> dict:
    objective = plan.get("objective_assessment") or {}
    governance = plan.get("governance_assessment") or {}

    return {
        "planning_method": plan.get("planning_method"),
        "selected_site_ids": plan.get("selected_site_ids", []),
        "site_count": len(plan.get("sites", [])),
        "product_recovery_order_count": len(
            plan.get("recovery_order", [])
        ),
        "data_domain_recovery_order_count": len(
            plan.get("data_domain_recovery_order", [])
        ),
        "product_dependency_count": len(
            plan.get("product_dependencies", [])
        ),
        "data_domain_dependency_count": plan.get(
            "data_domain_dependency_count",
            0,
        ),
        "cyclic_product_ids": plan.get(
            "cyclic_product_ids",
            [],
        ),
        "blocked_product_ids": plan.get(
            "blocked_product_ids",
            [],
        ),
        "cyclic_data_domain_ids": plan.get(
            "cyclic_data_domain_ids",
            [],
        ),
        "blocked_data_domain_ids": plan.get(
            "blocked_data_domain_ids",
            [],
        ),
        "unresolved_external_dependency_count": plan.get(
            "unresolved_external_dependency_count",
            0,
        ),
        "unresolved_external_data_domain_dependency_count": plan.get(
            "unresolved_external_data_domain_dependency_count",
            0,
        ),
        "objective_configuration_complete": objective.get(
            "objective_configuration_complete",
            False,
        ),
        "governance_readiness_status": governance.get(
            "readiness_status"
        ),
        "eligible_for_human_review": governance.get(
            "eligible_for_human_review",
            False,
        ),
        "evidence_independently_verified": False,
        "execution_authorized": False,
        "execution_performed": False,
        "infrastructure_modified": False,
        "warnings": plan.get("warnings", [])[:50],
    }


@router.post(
    "/batch-recovery-plan",
    response_model=BatchRecoveryPlanResponse,
)
def create_batch_recovery_plan(
    payload: BatchRecoveryPlanRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    tenant_id = getattr(current_user, "tenant_id", None)

    if tenant_id is None:
        raise HTTPException(
            status_code=403,
            detail="A tenant context is required.",
        )

    try:
        plan = build_batch_recovery_plan(
            db=db,
            tenant_id=tenant_id,
            site_ids=payload.site_ids,
        )

        governance = assess_batch_recovery_governance(
            evidence=payload.evidence,
            human_approvals=payload.human_approvals,
            objective_assessment=plan["objective_assessment"],
            cyclic_product_ids=plan["cyclic_product_ids"],
            blocked_product_ids=plan["blocked_product_ids"],
            unresolved_external_dependency_count=plan[
                "unresolved_external_dependency_count"
            ],
            unresolved_external_data_domain_dependency_count=plan[
                "unresolved_external_data_domain_dependency_count"
            ],
            cyclic_data_domain_ids=plan[
                "cyclic_data_domain_ids"
            ],
            blocked_data_domain_ids=plan[
                "blocked_data_domain_ids"
            ],
        )

        plan["governance_assessment"] = governance

        plan_id = str(uuid4())

        audit_record = AuditLog(
            user_id=getattr(current_user, "id", None),
            tenant_id=str(tenant_id),
            action="batch_recovery_plan_generated",
            resource_type="batch_recovery_plan",
            resource_id=plan_id,
            details=_build_audit_details(plan),
        )

        db.add(audit_record)
        db.commit()

        return plan

    except ValueError as exc:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception(
            "Database error while recording batch recovery plan."
        )
        raise HTTPException(
            status_code=500,
            detail="The recovery plan could not be recorded.",
        ) from exc

    except Exception as exc:
        db.rollback()
        logger.exception(
            "Unexpected error while generating batch recovery plan."
        )
        raise HTTPException(
            status_code=500,
            detail="The batch recovery plan could not be generated.",
        ) from exc
