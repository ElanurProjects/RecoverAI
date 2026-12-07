
"""Governance checks for regional failover and failback decisions.

This module evaluates declared configuration and supplied evidence only.
It does not connect to infrastructure or execute recovery operations.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence


GOVERNANCE_METHOD = "regional_recovery_governance_v1"

FAILOVER_EVIDENCE = (
    "replication_verified",
    "capacity_verified",
    "dependency_validation_passed",
    "monitoring_verified",
    "rollback_plan_verified",
)

FAILBACK_EVIDENCE = (
    "incident_resolved",
    "source_region_stable",
    "replication_resynchronized",
    "capacity_verified",
    "dependency_validation_passed",
    "monitoring_verified",
    "rollback_plan_verified",
)

REQUIRED_APPROVALS = (
    "technical_owner_approved",
    "business_owner_approved",
    "incident_commander_approved",
)


def _value(item: Mapping[str, Any] | None, key: str, default: Any = None) -> Any:
    if not isinstance(item, Mapping):
        return default
    return item.get(key, default)


def _is_confirmed(evidence: Mapping[str, Any], key: str) -> bool:
    return evidence.get(key) is True


def _region_status(region: Mapping[str, Any] | None) -> str:
    return str(_value(region, "status", "unknown")).strip().lower()


def _region_name(region: Mapping[str, Any] | None) -> str | None:
    name = _value(region, "name")
    return str(name) if name is not None else None


def _region_id(region: Mapping[str, Any] | None) -> str | None:
    value = _value(region, "id")
    return str(value) if value is not None else None


def _build_evidence_checklist(
    required_keys: Sequence[str],
    evidence: Mapping[str, Any],
) -> list[dict[str, Any]]:
    return [
        {
            "key": key,
            "confirmed": _is_confirmed(evidence, key),
            "status": "confirmed" if _is_confirmed(evidence, key) else "missing",
        }
        for key in required_keys
    ]


def assess_regional_recovery_decision(
    *,
    action: str,
    source_region: Mapping[str, Any],
    target_region: Mapping[str, Any],
    affected_services: Sequence[Mapping[str, Any]],
    evidence: Mapping[str, Any] | None = None,
    approvals: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Assess whether a regional recovery proposal is ready for human review.

    `source_region` is the region currently serving the affected workload.
    `target_region` is the proposed destination region.

    Evidence and approvals are caller-supplied attestations. They are not
    independently verified by this module.
    """

    normalized_action = str(action).strip().lower()
    evidence_data = evidence if isinstance(evidence, Mapping) else {}
    approval_data = approvals if isinstance(approvals, Mapping) else {}

    if normalized_action not in {"failover", "failback"}:
        raise ValueError("action must be either 'failover' or 'failback'")

    blockers: list[str] = []
    warnings: list[str] = []

    source_id = _region_id(source_region)
    target_id = _region_id(target_region)

    if not source_id:
        blockers.append("Source region is missing a valid identifier.")

    if not target_id:
        blockers.append("Target region is missing a valid identifier.")

    if source_id and target_id and source_id == target_id:
        blockers.append("Source and target regions must be different.")

    if _region_status(target_region) != "active":
        blockers.append(
            "Target region must have an active configured status."
        )

    if not affected_services:
        blockers.append("No affected services were supplied for assessment.")

    services_without_region = [
        str(_value(service, "name", _value(service, "id", "unknown")))
        for service in affected_services
        if not _value(service, "region_id")
    ]

    if services_without_region:
        blockers.append(
            "Some affected services have no assigned region: "
            + ", ".join(services_without_region)
        )

    recovery_mode = str(
        _value(target_region, "recovery_mode", "unspecified")
    ).strip().lower()

    supported_modes = {
        "active-active",
        "active-passive",
        "pilot-light",
        "backup-restore",
    }

    if recovery_mode not in supported_modes:
        blockers.append(
            "Target region has an unsupported or unspecified recovery mode."
        )

    if normalized_action == "failover":
        required_evidence = list(FAILOVER_EVIDENCE)

        if recovery_mode in {"pilot-light", "backup-restore"}:
            required_evidence.append("backup_verified")

    else:
        required_evidence = list(FAILBACK_EVIDENCE)

    evidence_checklist = _build_evidence_checklist(
        required_evidence,
        evidence_data,
    )

    for item in evidence_checklist:
        if not item["confirmed"]:
            blockers.append(
                f"Required evidence is missing: {item['key']}."
            )

    approval_checklist = [
        {
            "key": key,
            "approved": approval_data.get(key) is True,
            "status": (
                "approved"
                if approval_data.get(key) is True
                else "pending"
            ),
        }
        for key in REQUIRED_APPROVALS
    ]

    for item in approval_checklist:
        if not item["approved"]:
            blockers.append(
                f"Required human approval is pending: {item['key']}."
            )

    if normalized_action == "failover":
        if _region_status(source_region) == "unavailable":
            warnings.append(
                "The source region is declared unavailable; confirm the "
                "incident scope and avoid relying on source-region telemetry."
            )
        elif _region_status(source_region) not in {"active", "degraded"}:
            warnings.append(
                "The source region status is not confirmed as active or degraded."
            )
    else:
        if _region_status(source_region) != "active":
            blockers.append(
                "The currently serving region must be active before failback."
            )

    if not blockers:
        decision_status = "eligible_for_human_review"
        summary = (
            "The supplied checks are complete. The proposal may proceed "
            "to an authorized human review; no recovery operation is executed."
        )
    else:
        decision_status = "blocked"
        summary = (
            "The proposal is blocked until the listed evidence and approval "
            "requirements are satisfied."
        )

    return {
        "governance_method": GOVERNANCE_METHOD,
        "action": normalized_action,
        "decision_status": decision_status,
        "summary": summary,
        "source_region": {
            "id": source_id,
            "name": _region_name(source_region),
            "status": _region_status(source_region),
        },
        "target_region": {
            "id": target_id,
            "name": _region_name(target_region),
            "status": _region_status(target_region),
            "recovery_mode": recovery_mode,
        },
        "affected_service_count": len(affected_services),
        "evidence_checklist": evidence_checklist,
        "approval_checklist": approval_checklist,
        "blockers": blockers,
        "warnings": warnings,
        "operational_readiness_verified": False,
        "evidence_independently_verified": False,
        "human_review_required": True,
        "infrastructure_execution_available": False,
        "execution_authorized": False,
        "failover_executed": False,
        "failback_executed": False,
        "infrastructure_modified": False,
        "limitations": [
            "Region status and recovery mode are configured inventory values.",
            "Evidence and approvals are caller-supplied attestations.",
            "Replication, backup integrity, capacity, and monitoring are not "
            "independently inspected.",
            "This assessment does not issue infrastructure commands or "
            "perform failover, failback, rollback, or traffic changes.",
        ],
    }
