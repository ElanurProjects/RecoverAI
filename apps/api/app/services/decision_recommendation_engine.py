
from __future__ import annotations

from typing import Any, Mapping, Sequence


RECOMMENDATION_METHOD = "explainable_recovery_decision_rules_v1"


def _number(value: Any, default: float | None = None) -> float | None:
    try:
        if value is None or isinstance(value, bool):
            return default
        result = float(value)
        return result if result == result and abs(result) != float("inf") else default
    except (TypeError, ValueError):
        return default


def _text(value: Any, default: str = "") -> str:
    if value is None:
        return default
    return str(getattr(value, "value", value)).strip()


def _add(
    recommendations: list[dict[str, Any]],
    *,
    priority: str,
    category: str,
    title: str,
    action: str,
    reason: str,
    evidence: Mapping[str, Any] | None = None,
) -> None:
    recommendations.append(
        {
            "priority": priority,
            "category": category,
            "title": title,
            "recommended_action": action,
            "reason": reason,
            "evidence": dict(evidence or {}),
            "requires_human_approval": True,
        }
    )


def generate_explainable_recommendations(
    recovery_plan: Sequence[Mapping[str, Any]] | None,
    service_assessments: Sequence[Mapping[str, Any]] | None = None,
    *,
    risk_score: Any = None,
    risk_level: Any = None,
    cycle_detected: bool = False,
) -> dict[str, Any]:
    """
    Generate deterministic, explainable decision-support recommendations.

    This function evaluates configured inventory and planning metadata only.
    It does not inspect live infrastructure or execute recovery operations.
    """
    steps = [dict(item) for item in (recovery_plan or []) if isinstance(item, Mapping)]
    assessments = [
        dict(item)
        for item in (service_assessments or [])
        if isinstance(item, Mapping)
    ]

    recommendations: list[dict[str, Any]] = []

    if cycle_detected:
        _add(
            recommendations,
            priority="critical",
            category="dependency_integrity",
            title="Resolve the dependency cycle",
            action=(
                "Review the affected service dependencies, remove or correct "
                "the circular relationship, and regenerate the recovery plan."
            ),
            reason=(
                "The dependency graph contains a cycle. A safe dependency "
                "ordering cannot be established from the current graph."
            ),
            evidence={"cycle_detected": True},
        )

    score = _number(risk_score)
    level = _text(risk_level).lower()

    if score is not None and score >= 80 or level == "critical":
        _add(
            recommendations,
            priority="critical",
            category="incident_risk",
            title="Escalate incident review",
            action=(
                "Request incident-commander review and confirm the business "
                "impact, affected services, and recovery objectives."
            ),
            reason=(
                "The supplied incident risk assessment is in the critical "
                "range; the impact and recovery priorities require human review."
            ),
            evidence={"risk_score": score, "risk_level": level or None},
        )
    elif score is not None and score >= 60 or level == "high":
        _add(
            recommendations,
            priority="high",
            category="incident_risk",
            title="Prioritize incident coordination",
            action=(
                "Review service ownership, business impact, and recovery "
                "responsibilities with the incident response team."
            ),
            reason=(
                "The supplied incident risk assessment is in the high range."
            ),
            evidence={"risk_score": score, "risk_level": level or None},
        )

    high_pressure_services = []
    high_risk_services = []
    unassigned_region_services = []
    degraded_region_services = []
    slow_recovery_mode_services = []

    for item in assessments:
        name = _text(item.get("service"), "Unknown service")
        pressure_level = _text(item.get("target_pressure_level")).lower()
        pressure_score = _number(item.get("target_pressure_score"))
        service_risk = _number(item.get("service_risk_score"))
        criticality = _number(item.get("criticality_score"))

        if pressure_level == "high" or (
            pressure_score is not None and pressure_score >= 80
        ):
            high_pressure_services.append(
                {"service": name, "score": pressure_score, "level": pressure_level}
            )

        if service_risk is not None and service_risk >= 75:
            high_risk_services.append(
                {"service": name, "score": service_risk}
            )

        region = item.get("region")
        region = region if isinstance(region, Mapping) else {}
        region_status = _text(region.get("status")).lower()
        recovery_mode = _text(region.get("recovery_mode")).lower()

        if not region:
            unassigned_region_services.append(name)
        elif region_status in {"degraded", "unavailable", "inactive"}:
            degraded_region_services.append(
                {"service": name, "region": _text(region.get("name")), "status": region_status}
            )

        if recovery_mode in {"pilot-light", "backup-restore"}:
            slow_recovery_mode_services.append(
                {"service": name, "recovery_mode": recovery_mode}
            )

        if criticality is not None and criticality >= 85:
            _add(
                recommendations,
                priority="high",
                category="business_impact",
                title=f"Confirm business priority for {name}",
                action=(
                    f"Confirm the business owner, operational impact, and "
                    f"recovery dependencies for {name} before approving restoration."
                ),
                reason=(
                    f"{name} has a configured criticality score of "
                    f"{criticality:.1f}/100."
                ),
                evidence={"service": name, "criticality_score": criticality},
            )

    if high_pressure_services:
        _add(
            recommendations,
            priority="high",
            category="recovery_objectives",
            title="Review services under high RTO/RPO pressure",
            action=(
                "Validate the configured RTO/RPO targets with service owners "
                "and review whether the proposed recovery order reflects "
                "business priorities."
            ),
            reason=(
                f"{len(high_pressure_services)} service assessment(s) have "
                "high target pressure. This indicates configured objective "
                "pressure, not measured recovery performance."
            ),
            evidence={"services": high_pressure_services},
        )

    if high_risk_services:
        _add(
            recommendations,
            priority="high",
            category="service_risk",
            title="Review high-risk services",
            action=(
                "Check the affected services' dependencies, ownership, "
                "recovery prerequisites, and current incident impact."
            ),
            reason=(
                f"{len(high_risk_services)} service assessment(s) have a "
                "risk score of at least 75/100."
            ),
            evidence={"services": high_risk_services},
        )

    if degraded_region_services:
        _add(
            recommendations,
            priority="high",
            category="regional_resilience",
            title="Review services in degraded or unavailable regions",
            action=(
                "Confirm the region's actual operational state, target-region "
                "capacity, replication health, and dependency compatibility "
                "before considering a regional recovery decision."
            ),
            reason=(
                f"{len(degraded_region_services)} service(s) are associated "
                "with regions configured as degraded, unavailable, or inactive."
            ),
            evidence={"services": degraded_region_services},
        )

    if unassigned_region_services:
        _add(
            recommendations,
            priority="moderate",
            category="regional_resilience",
            title="Assign regions to unassigned services",
            action=(
                "Confirm each service's deployment region and update the "
                "tenant inventory so regional impact analysis has a defined basis."
            ),
            reason=(
                f"{len(unassigned_region_services)} service assessment(s) "
                "do not contain region information."
            ),
            evidence={
                "service_count": len(unassigned_region_services),
                "services": unassigned_region_services[:20],
            },
        )

    if slow_recovery_mode_services:
        _add(
            recommendations,
            priority="moderate",
            category="recovery_readiness",
            title="Verify backup and recovery prerequisites",
            action=(
                "Review backup freshness, restore procedures, recovery "
                "capacity, and documented restoration tests for the listed services."
            ),
            reason=(
                "The configured recovery modes include pilot-light or "
                "backup-restore, which may require additional restoration steps."
            ),
            evidence={"services": slow_recovery_mode_services},
        )

    if not steps and not cycle_detected:
        _add(
            recommendations,
            priority="moderate",
            category="plan_completeness",
            title="Review recovery plan coverage",
            action=(
                "Confirm the failed service exists in the tenant inventory, "
                "check its dependencies, and regenerate the plan."
            ),
            reason="The planner did not return any recovery steps.",
            evidence={"recovery_step_count": 0},
        )

    if not recommendations:
        _add(
            recommendations,
            priority="informational",
            category="plan_review",
            title="Continue human review of the proposed plan",
            action=(
                "Confirm service ownership, dependency accuracy, recovery "
                "prerequisites, and business approval before any operational action."
            ),
            reason=(
                "No high-priority rule was triggered by the available "
                "planning metadata. This does not establish production readiness."
            ),
            evidence={
                "recovery_step_count": len(steps),
                "service_assessment_count": len(assessments),
            },
        )

    priority_order = {
        "critical": 0,
        "high": 1,
        "moderate": 2,
        "informational": 3,
    }
    recommendations.sort(
        key=lambda item: (
            priority_order.get(item["priority"], 4),
            item["category"],
            item["title"],
        )
    )

    counts = {
        level: sum(1 for item in recommendations if item["priority"] == level)
        for level in priority_order
    }

    return {
        "available": True,
        "method": RECOMMENDATION_METHOD,
        "recommendation_count": len(recommendations),
        "priority_counts": counts,
        "recommendations": recommendations,
        "basis": (
            "Configured tenant inventory, service risk assessments, declared "
            "RTO/RPO target pressure, region metadata, and dependency-plan results."
        ),
        "limitations": [
            "Recommendations are generated by deterministic rules, not a generative AI model.",
            "The engine does not inspect live infrastructure, telemetry, replication, or backup systems.",
            "Configured region status and recovery mode are not independently verified.",
            "Recommendations require review and approval by authorized personnel.",
            "No recovery, failover, failback, or infrastructure change is executed.",
        ],
    }
