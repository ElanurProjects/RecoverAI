
EVIDENCE_FIELDS = (
    "backup_verified",
    "replication_verified",
    "capacity_verified",
    "dependency_validation_passed",
    "rollback_plan_verified",
)

APPROVAL_FIELDS = (
    "technical_owner_approved",
    "business_owner_approved",
    "incident_commander_approved",
)


def _as_dict(value):
    if value is None:
        return {}

    if hasattr(value, "model_dump"):
        return value.model_dump()

    if isinstance(value, dict):
        return value

    return {}


def assess_batch_recovery_governance(
    evidence,
    human_approvals,
    objective_assessment,
    cyclic_product_ids,
    blocked_product_ids,
    unresolved_external_dependency_count,
    unresolved_external_data_domain_dependency_count,
    cyclic_data_domain_ids=None,
    blocked_data_domain_ids=None,
):
    """
    Evaluate submitted evidence declarations and structural blockers.

    Submitted boolean values are not independently verified.
    This function does not authorize or execute recovery operations.
    """

    evidence_data = _as_dict(evidence)
    approval_data = _as_dict(human_approvals)
    objective_data = _as_dict(objective_assessment)

    cyclic_data_domain_ids = cyclic_data_domain_ids or []
    blocked_data_domain_ids = blocked_data_domain_ids or []

    submitted_evidence = {
        field: evidence_data.get(field) is True
        for field in EVIDENCE_FIELDS
    }

    submitted_approvals = {
        field: approval_data.get(field) is True
        for field in APPROVAL_FIELDS
    }

    evidence_not_submitted = [
        field
        for field, value in submitted_evidence.items()
        if not value
    ]

    approvals_pending = [
        field
        for field, value in submitted_approvals.items()
        if not value
    ]

    warnings = []

    if evidence_not_submitted:
        warnings.append(
            "Required evidence declarations are incomplete. "
            "The plan cannot be considered ready for human review."
        )

    if cyclic_product_ids:
        warnings.append(
            "Product dependency cycles remain unresolved."
        )

    if blocked_product_ids:
        warnings.append(
            "Products downstream of product dependency cycles remain blocked."
        )

    if cyclic_data_domain_ids:
        warnings.append(
            "Data-domain dependency cycles remain unresolved."
        )

    if blocked_data_domain_ids:
        warnings.append(
            "Data domains downstream of data-domain dependency cycles remain blocked."
        )

    if unresolved_external_dependency_count:
        warnings.append(
            "Required external product dependencies need separate assessment."
        )

    if unresolved_external_data_domain_dependency_count:
        warnings.append(
            "Required external data-domain dependencies need separate assessment."
        )

    if not objective_data.get(
        "objective_configuration_complete",
        False,
    ):
        warnings.append(
            "RTO/RPO objective configuration is incomplete."
        )

    if approvals_pending:
        warnings.append(
            "Human approval declarations are incomplete."
        )

    warnings.append(
        "Submitted evidence and approval values are declarations only; "
        "they have not been independently verified."
    )

    structural_blockers = bool(
        cyclic_product_ids
        or blocked_product_ids
        or cyclic_data_domain_ids
        or blocked_data_domain_ids
        or unresolved_external_dependency_count
        or unresolved_external_data_domain_dependency_count
        or not objective_data.get(
            "objective_configuration_complete",
            False,
        )
    )

    all_evidence_declared = not evidence_not_submitted

    eligible_for_human_review = (
        all_evidence_declared
        and not structural_blockers
    )

    if structural_blockers:
        readiness_status = "blocked"

    elif not all_evidence_declared:
        readiness_status = "evidence_incomplete"

    elif approvals_pending:
        readiness_status = "pending_human_approval"

    else:
        readiness_status = "ready_for_human_review"

    return {
        "readiness_status": readiness_status,
        "submitted_evidence": submitted_evidence,
        "evidence_not_submitted": evidence_not_submitted,
        "submitted_human_approvals": submitted_approvals,
        "approvals_pending": approvals_pending,
        "evidence_independently_verified": False,
        "eligible_for_human_review": eligible_for_human_review,
        "execution_authorized": False,
        "governance_warnings": warnings,
    }
