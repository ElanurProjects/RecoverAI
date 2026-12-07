
from collections import Counter
from typing import Any, Mapping


VALIDATION_METHOD = "recovery_plan_validation_v1"

PASS = "passed"
WARNING = "warning"
BLOCKED = "blocked"


def _check(
    check_id: str,
    status: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "check_id": check_id,
        "status": status,
        "message": message,
        "details": details or {},
    }


def _as_mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)) and value >= 0:
        return float(value)
    return None


def _service_name(item: Mapping[str, Any]) -> str | None:
    value = item.get("service")
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _evidence_value(
    evidence: Mapping[str, Any],
    keys: tuple[str, ...],
) -> bool | None:
    for key in keys:
        value = evidence.get(key)

        if isinstance(value, bool):
            return value

        if isinstance(value, Mapping):
            verified = value.get("verified")
            if isinstance(verified, bool):
                return verified

    return None


def validate_recovery_plan(
    plan: Mapping[str, Any],
    evidence: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Validate the structure and configured objectives of a recovery plan.

    This function does not verify real backups, replication, infrastructure
    capacity, monitoring, or failover readiness. Such evidence must be
    supplied explicitly and independently verified by an authorized source.
    """

    plan = _as_mapping(plan)
    evidence = _as_mapping(
        evidence if evidence is not None
        else plan.get("validation_evidence", {})
    )

    checks: list[dict[str, Any]] = []

    steps_value = plan.get("recovery_plan", [])
    steps = steps_value if isinstance(steps_value, list) else []

    assessments_value = plan.get("service_risk_assessments", [])
    assessments = (
        assessments_value
        if isinstance(assessments_value, list)
        else []
    )

    cycle_detected = bool(plan.get("cycle_detected", False))

    # 1. Dependency graph and recovery order.
    if cycle_detected:
        checks.append(_check(
            "dependency_cycle",
            BLOCKED,
            "A dependency cycle prevents a safe recovery sequence.",
            {
                "blocked_services": plan.get("blocked_services", []),
            },
        ))
    else:
        checks.append(_check(
            "dependency_cycle",
            PASS,
            "The planner did not report a dependency cycle.",
        ))

    # 2. Recovery steps.
    if not steps:
        checks.append(_check(
            "recovery_steps_present",
            BLOCKED,
            "No executable recovery steps are available in the plan.",
        ))
    else:
        checks.append(_check(
            "recovery_steps_present",
            PASS,
            "The plan contains recovery steps.",
            {"step_count": len(steps)},
        ))

    # 3. Validate step structure and numbering.
    valid_steps = [
        item for item in steps
        if isinstance(item, Mapping)
    ]

    if len(valid_steps) != len(steps):
        checks.append(_check(
            "step_structure",
            BLOCKED,
            "One or more recovery steps are not valid objects.",
            {
                "total_steps": len(steps),
                "valid_steps": len(valid_steps),
            },
        ))
    else:
        checks.append(_check(
            "step_structure",
            PASS,
            "All recovery steps have a valid object structure.",
        ))

    step_numbers = [
        item.get("step")
        for item in valid_steps
    ]

    if valid_steps and all(
        isinstance(value, int) and not isinstance(value, bool)
        for value in step_numbers
    ):
        expected = list(range(1, len(valid_steps) + 1))
        if sorted(step_numbers) == expected:
            checks.append(_check(
                "step_numbering",
                PASS,
                "Recovery step numbering is continuous and unique.",
            ))
        else:
            checks.append(_check(
                "step_numbering",
                BLOCKED,
                "Recovery step numbering contains gaps or duplicates.",
                {"observed": step_numbers, "expected": expected},
            ))
    elif valid_steps:
        checks.append(_check(
            "step_numbering",
            WARNING,
            "Step numbering could not be fully verified.",
        ))

    # 4. Duplicate service names.
    names = [
        _service_name(item)
        for item in valid_steps
    ]
    normalized_names = [
        name.casefold()
        for name in names
        if name
    ]
    duplicates = sorted(
        name
        for name, count in Counter(normalized_names).items()
        if count > 1
    )

    if duplicates:
        checks.append(_check(
            "duplicate_services",
            BLOCKED,
            "The recovery plan contains duplicate service steps.",
            {"duplicate_services": duplicates},
        ))
    else:
        checks.append(_check(
            "duplicate_services",
            PASS,
            "No duplicate service steps were detected.",
        ))

    # 5. Failed service should precede dependent recovery steps.
    failed_positions = [
        index
        for index, item in enumerate(valid_steps)
        if str(item.get("impact_level", "")).casefold() == "failed"
    ]

    if len(failed_positions) > 1:
        checks.append(_check(
            "failed_service_order",
            WARNING,
            "More than one step is marked as the original failed service.",
        ))
    elif failed_positions and failed_positions[0] != 0:
        checks.append(_check(
            "failed_service_order",
            BLOCKED,
            "The original failed service is not first in the recovery sequence.",
            {"failed_service_position": failed_positions[0] + 1},
        ))
    elif failed_positions:
        checks.append(_check(
            "failed_service_order",
            PASS,
            "The original failed service is first in the recovery sequence.",
        ))
    else:
        checks.append(_check(
            "failed_service_order",
            WARNING,
            "The original failed service could not be identified in the steps.",
        ))

    # 6. RTO/RPO objective coverage.
    missing_rto: list[str] = []
    missing_rpo: list[str] = []

    for item in assessments:
        if not isinstance(item, Mapping):
            continue

        name = _service_name(item) or "unknown_service"

        if _number(item.get("rto_minutes")) is None:
            missing_rto.append(name)

        if _number(item.get("rpo_minutes")) is None:
            missing_rpo.append(name)

    if missing_rto:
        checks.append(_check(
            "rto_objective_coverage",
            WARNING,
            "RTO objectives are missing for some affected services.",
            {"services_without_rto": sorted(set(missing_rto))},
        ))
    else:
        checks.append(_check(
            "rto_objective_coverage",
            PASS,
            "RTO objectives are present for assessed services.",
        ))

    if missing_rpo:
        checks.append(_check(
            "rpo_objective_coverage",
            WARNING,
            "RPO objectives are missing for some affected services.",
            {"services_without_rpo": sorted(set(missing_rpo))},
        ))
    else:
        checks.append(_check(
            "rpo_objective_coverage",
            PASS,
            "RPO objectives are present for assessed services.",
        ))

    # 7. Compare heuristic per-step estimates with configured RTO targets.
    prediction = _as_mapping(
        plan.get("recovery_time_prediction", {})
    )
    estimates_value = prediction.get("step_estimates", [])
    estimates = (
        estimates_value
        if isinstance(estimates_value, list)
        else []
    )

    assessment_by_name = {
        name.casefold(): item
        for item in assessments
        if isinstance(item, Mapping)
        and (name := _service_name(item))
    }

    rto_exceedances: list[dict[str, Any]] = []

    for estimate in estimates:
        if not isinstance(estimate, Mapping):
            continue

        name = _service_name(estimate)
        if not name:
            continue

        assessment = assessment_by_name.get(name.casefold())
        if not assessment:
            continue

        rto = _number(assessment.get("rto_minutes"))
        estimated = _number(estimate.get("estimated_minutes"))

        if rto is not None and estimated is not None and estimated > rto:
            rto_exceedances.append({
                "service": name,
                "estimated_minutes": estimated,
                "rto_minutes": rto,
            })

    if not prediction.get("available", False):
        checks.append(_check(
            "recovery_time_estimate",
            WARNING,
            "A recovery-time estimate is unavailable.",
        ))
    elif rto_exceedances:
        checks.append(_check(
            "recovery_time_estimate",
            WARNING,
            "Some heuristic step estimates exceed configured RTO targets.",
            {"rto_exceedances": rto_exceedances},
        ))
    else:
        checks.append(_check(
            "recovery_time_estimate",
            PASS,
            "Available step estimates do not exceed the RTO values that could be compared.",
            {
                "estimate_method": prediction.get("method"),
                "comparison_scope": "configured_targets_only",
            },
        ))

    # 8. Backup and replication evidence.
    backup_verified = _evidence_value(
        evidence,
        ("backup_integrity_verified", "backup_verified"),
    )
    replication_verified = _evidence_value(
        evidence,
        ("replication_health_verified", "replication_verified"),
    )

    if backup_verified is True:
        backup_status = PASS
        backup_message = "Backup integrity evidence was explicitly supplied as verified."
    elif backup_verified is False:
        backup_status = BLOCKED
        backup_message = "Backup integrity evidence was explicitly supplied as failed."
    else:
        backup_status = WARNING
        backup_message = "Backup integrity has not been independently verified."

    checks.append(_check(
        "backup_integrity",
        backup_status,
        backup_message,
    ))

    if replication_verified is True:
        replication_status = PASS
        replication_message = "Replication health evidence was explicitly supplied as verified."
    elif replication_verified is False:
        replication_status = BLOCKED
        replication_message = "Replication health evidence was explicitly supplied as failed."
    else:
        replication_status = WARNING
        replication_message = "Replication health has not been independently verified."

    checks.append(_check(
        "replication_health",
        replication_status,
        replication_message,
    ))

    # 9. Failover safety evidence and human approvals.
    required_failover_evidence = (
        "replication_verified",
        "capacity_verified",
        "dependency_validation_passed",
        "monitoring_verified",
        "rollback_plan_verified",
    )

    required_approvals = (
        "technical_owner_approved",
        "business_owner_approved",
        "incident_commander_approved",
    )

    missing_evidence = [
        key for key in required_failover_evidence
        if evidence.get(key) is not True
    ]
    failed_evidence = [
        key for key in required_failover_evidence
        if evidence.get(key) is False
    ]

    missing_approvals = [
        key for key in required_approvals
        if evidence.get(key) is not True
    ]
    rejected_approvals = [
        key for key in required_approvals
        if evidence.get(key) is False
    ]

    if failed_evidence or rejected_approvals:
        failover_review_status = "blocked"
        failover_check_status = BLOCKED
        failover_message = (
            "Failover safety review is blocked by failed evidence "
            "or rejected approval."
        )
    elif missing_evidence or missing_approvals:
        failover_review_status = "evidence_incomplete"
        failover_check_status = WARNING
        failover_message = (
            "Failover safety evidence or required human approvals "
            "have not all been supplied."
        )
    else:
        failover_review_status = "eligible_for_human_review"
        failover_check_status = WARNING
        failover_message = (
            "All required fields were supplied as true. Independent "
            "verification and authorized human review are still required."
        )

    failover_safety_review = {
        "status": failover_review_status,
        "required_evidence": list(required_failover_evidence),
        "missing_evidence": missing_evidence,
        "failed_evidence": failed_evidence,
        "required_approvals": list(required_approvals),
        "missing_approvals": missing_approvals,
        "rejected_approvals": rejected_approvals,
        "execution_authorized": False,
        "failover_executed": False,
        "basis": "explicitly_supplied_evidence_and_approval_fields",
    }

    checks.append(_check(
        "failover_safety_review",
        failover_check_status,
        failover_message,
        failover_safety_review,
    ))
    blocked_count = sum(
        1 for item in checks if item["status"] == BLOCKED
    )
    warning_count = sum(
        1 for item in checks if item["status"] == WARNING
    )
    passed_count = sum(
        1 for item in checks if item["status"] == PASS
    )

    if blocked_count:
        overall_status = "blocked"
    elif warning_count:
        overall_status = "passed_with_warnings"
    else:
        overall_status = "passed"

    return {
        "method": VALIDATION_METHOD,
        "status": overall_status,
        "valid": blocked_count == 0,
        "check_count": len(checks),
        "passed_count": passed_count,
        "warning_count": warning_count,
        "blocked_count": blocked_count,
        "checks": checks,
        "backup_integrity_verified": backup_verified is True,
        "replication_health_verified": replication_verified is True,
        "failover_safety_review": failover_safety_review,
        "operational_readiness_verified": False,
        "failover_executed": False,
        "recovery_executed": False,
        "basis": "recovery_plan_metadata_and_explicitly_supplied_evidence",
        "limitations": [
            "This validation checks plan structure and configured metadata only.",
            "Backup and replication states are not queried from infrastructure.",
            "RTO and RPO values are configured objectives, not measured outcomes.",
            "A heuristic recovery-time estimate is not a measured recovery result.",
            "Infrastructure capacity, live health, and failover readiness are not verified.",
            "No failover, failback, or recovery operation is executed.",
        ],
    }
