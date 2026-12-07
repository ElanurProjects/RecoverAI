
"""Transparent heuristic recovery-time estimation.

This module does not measure production recovery time. It produces
an indicative planning estimate from configured inventory metadata.
"""

from __future__ import annotations

import math
from typing import Any


BASE_SERVICE_MINUTES = 20

RECOVERY_MODE_FACTORS = {
    "active-active": 0.85,
    "active-passive": 1.0,
    "pilot-light": 1.35,
    "backup-restore": 1.75,
}

REGION_STATUS_FACTORS = {
    "active": 1.0,
    "degraded": 1.2,
    "unavailable": 1.5,
    "inactive": 1.25,
}


def _number(value: Any, default: float = 0.0) -> float:
    if isinstance(value, bool):
        return default

    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return default

    if not math.isfinite(result):
        return default

    return result


def _estimate_step_minutes(item: dict) -> tuple[int, list[str]]:
    reasons = []

    criticality = max(
        0.0,
        min(100.0, _number(item.get("criticality_score"), 50.0)),
    )
    depth = max(0, int(_number(item.get("dependency_depth"), 0)))

    region = item.get("region")
    if not isinstance(region, dict):
        region = {}

    recovery_mode = (
        item.get("region_recovery_mode")
        or region.get("recovery_mode")
    )
    region_status = (
        item.get("region_status")
        or region.get("status")
    )

    mode_factor = RECOVERY_MODE_FACTORS.get(
        str(recovery_mode).lower(),
        1.15,
    )
    status_factor = REGION_STATUS_FACTORS.get(
        str(region_status).lower(),
        1.15,
    )

    criticality_factor = 1.0 + (criticality / 200.0)
    dependency_factor = 1.0 + min(depth, 10) * 0.12

    estimate = (
        BASE_SERVICE_MINUTES
        * criticality_factor
        * dependency_factor
        * mode_factor
        * status_factor
    )

    reasons.append(
        f"Base planning allowance: {BASE_SERVICE_MINUTES} minutes per service."
    )
    reasons.append(
        f"Criticality factor: {criticality_factor:.2f}."
    )
    reasons.append(
        f"Dependency-depth factor: {dependency_factor:.2f}."
    )
    reasons.append(
        f"Configured recovery-mode factor: {mode_factor:.2f}."
    )
    reasons.append(
        f"Configured region-status factor: {status_factor:.2f}."
    )

    if not recovery_mode:
        reasons.append(
            "Recovery mode is missing; a conservative default factor was used."
        )

    if not region_status:
        reasons.append(
            "Region status is missing; a conservative default factor was used."
        )

    if item.get("region_assignment_status") == "unassigned":
        estimate *= 1.15
        reasons.append(
            "Unassigned regional placement adds a 15% planning allowance."
        )

    if item.get("target_pressure_level") == "high":
        reasons.append(
            "High RTO/RPO pressure is flagged for prioritization; "
            "it is not treated as proof of faster recovery."
        )

    return max(1, round(estimate)), reasons


def predict_recovery_time(
    recovery_steps: list[dict] | None,
    service_assessments: list[dict] | None = None,
    cycle_detected: bool = False,
) -> dict:
    """Estimate a conservative sequential recovery planning duration."""

    steps = [
        item
        for item in (recovery_steps or [])
        if isinstance(item, dict)
    ]

    assessments = [
        item
        for item in (service_assessments or [])
        if isinstance(item, dict)
    ]

    if cycle_detected:
        return {
            "available": False,
            "status": "blocked_by_dependency_cycle",
            "estimated_minutes": None,
            "lower_bound_minutes": None,
            "upper_bound_minutes": None,
            "service_count": len(assessments),
            "confidence": "unavailable",
            "method": "heuristic_sequential_recovery_estimate_v1",
            "basis": "configured_service_inventory_and_dependency_metadata",
            "assumptions": [
                "A dependency cycle prevents a safe recovery sequence.",
                "No duration estimate is provided until the dependency graph is corrected.",
            ],
            "limitations": [
                "No production recovery telemetry or historical recovery durations are used.",
                "The estimate does not verify backup, replication, capacity, or failover readiness.",
            ],
        }

    if not steps:
        return {
            "available": False,
            "status": "no_recovery_steps",
            "estimated_minutes": None,
            "lower_bound_minutes": None,
            "upper_bound_minutes": None,
            "service_count": 0,
            "confidence": "unavailable",
            "method": "heuristic_sequential_recovery_estimate_v1",
            "basis": "configured_service_inventory_and_dependency_metadata",
            "assumptions": [
                "A recovery sequence is required before duration can be estimated."
            ],
            "limitations": [
                "No production recovery telemetry or historical recovery durations are used."
            ],
        }

    step_estimates = []
    all_reasons = []

    for item in steps:
        minutes, reasons = _estimate_step_minutes(item)
        step_estimates.append(minutes)

        all_reasons.append({
            "service": item.get("service", "unknown"),
            "estimated_minutes": minutes,
            "reasons": reasons,
        })

    # Sequential sum is intentionally conservative. Parallel execution
    # is not assumed because actual capacity and orchestration are unknown.
    total_minutes = sum(step_estimates)

    metadata_values = []
    for item in steps:
        metadata_values.extend([
            item.get("criticality_score"),
            item.get("rto_minutes"),
            item.get("rpo_minutes"),
            item.get("region_recovery_mode"),
            item.get("region_status"),
        ])

    available_metadata = sum(
        value is not None for value in metadata_values
    )
    metadata_coverage = (
        available_metadata / len(metadata_values)
        if metadata_values
        else 0.0
    )

    if metadata_coverage >= 0.85:
        confidence = "moderate"
    elif metadata_coverage >= 0.50:
        confidence = "low"
    else:
        confidence = "very_low"

    lower_bound = max(1, round(total_minutes * 0.75))
    upper_bound = max(lower_bound, round(total_minutes * 1.35))

    return {
        "available": True,
        "status": "estimated",
        "estimated_minutes": total_minutes,
        "lower_bound_minutes": lower_bound,
        "upper_bound_minutes": upper_bound,
        "service_count": len(steps),
        "confidence": confidence,
        "metadata_coverage_percent": round(
            metadata_coverage * 100,
            2,
        ),
        "method": "heuristic_sequential_recovery_estimate_v1",
        "basis": "configured_service_inventory_and_dependency_metadata",
        "aggregation": "conservative_sequential_sum",
        "step_estimates": all_reasons,
        "assumptions": [
            "A 20-minute base planning allowance is used per service.",
            "Services are summed sequentially; parallel recovery is not assumed.",
            "Configured criticality, dependency depth, region status and recovery mode adjust the estimate.",
            "The estimate is not a measured RTO and is not a recovery-time guarantee.",
        ],
        "limitations": [
            "No production telemetry or historical recovery durations are used.",
            "Backup integrity, replication health and alternate-region capacity are not verified.",
            "Actual duration depends on people, tooling, workload, data volume and infrastructure conditions.",
            "The lower and upper bounds are heuristic planning ranges, not statistical confidence intervals.",
        ],
    }
