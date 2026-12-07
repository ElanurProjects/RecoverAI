
"""Explainable incident risk scoring for RecoverAI.

Scores are heuristic decision-support indicators, not probabilities
of failure or independently measured operational readiness.
"""

from __future__ import annotations

import math
from typing import Any, Mapping


SEVERITY_SCORES = {
    "low": 25,
    "medium": 50,
    "high": 75,
    "critical": 100,
}

LEGACY_WEIGHTS = {
    "severity": 0.35,
    "service_impact": 0.25,
    "rto_pressure": 0.20,
    "rpo_pressure": 0.20,
}

BASE_WEIGHTS = {
    "severity": 0.25,
    "service_impact": 0.20,
    "service_criticality": 0.20,
    "rto_pressure": 0.15,
    "rpo_pressure": 0.10,
    "regional_exposure": 0.10,
}

REGION_STATUS_SCORES = {
    "active": 0,
    "degraded": 65,
    "unavailable": 100,
    "inactive": 35,
}

RECOVERY_MODE_SCORES = {
    "active-active": 10,
    "active-passive": 35,
    "pilot-light": 65,
    "backup-restore": 100,
}


def _bounded_score(value: Any, default: int = 0) -> int:
    if isinstance(value, bool):
        return default

    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return default

    if not math.isfinite(number):
        return default

    return max(0, min(100, round(number)))


def _severity_score(severity: Any) -> int:
    value = getattr(severity, "value", severity)
    return SEVERITY_SCORES.get(str(value).lower(), 50)


def _minutes(value: Any, default: int = 0) -> int:
    if isinstance(value, bool):
        return default

    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        return default

    return max(0, number)


def calculate_rto_pressure(rto_minutes: int) -> int:
    minutes = _minutes(rto_minutes)

    if minutes <= 15:
        return 100
    if minutes <= 30:
        return 90
    if minutes <= 60:
        return 75
    if minutes <= 240:
        return 50
    if minutes <= 720:
        return 25
    return 10


def calculate_rpo_pressure(rpo_minutes: int) -> int:
    minutes = _minutes(rpo_minutes)

    if minutes == 0:
        return 100
    if minutes <= 5:
        return 90
    if minutes <= 15:
        return 75
    if minutes <= 60:
        return 50
    if minutes <= 240:
        return 25
    return 10


def _service_name(service: Any) -> str | None:
    if isinstance(service, Mapping):
        value = service.get("name")
    else:
        value = getattr(service, "name", None)

    return str(value).strip() if value is not None else None


def _service_criticality(service: Any) -> int | None:
    if isinstance(service, Mapping):
        value = service.get("criticality_score")
    else:
        value = getattr(service, "criticality_score", None)

    if value is None:
        return None

    return _bounded_score(value)


def _region_for_service(
    service: Any,
    regions_by_id: Mapping[str, Any],
) -> Any | None:
    if isinstance(service, Mapping):
        region_id = service.get("region_id")
    else:
        region_id = getattr(service, "region_id", None)

    if region_id is None:
        return None

    return regions_by_id.get(str(region_id))


def _region_value(region: Any, key: str, default: Any = None) -> Any:
    if isinstance(region, Mapping):
        return region.get(key, default)

    return getattr(region, key, default)


def _normalize_enum(value: Any) -> str:
    if value is None:
        return ""

    raw_value = getattr(value, "value", value)

    return (
        str(raw_value)
        .strip()
        .lower()
        .replace("_", "-")
        .replace(" ", "-")
    )


def _regional_exposure(region: Any) -> int | None:
    if region is None:
        return None

    status = _normalize_enum(_region_value(region, "status"))
    recovery_mode = _normalize_enum(
        _region_value(region, "recovery_mode")
    )

    status_score = REGION_STATUS_SCORES.get(status)
    mode_score = RECOVERY_MODE_SCORES.get(recovery_mode)

    available_scores = [
        score
        for score in (status_score, mode_score)
        if score is not None
    ]

    if not available_scores:
        return None

    return round(sum(available_scores) / len(available_scores))


def _weighted_score(
    factor_scores: Mapping[str, int | None],
    weights: Mapping[str, float],
) -> tuple[int, dict[str, float], dict[str, float]]:
    available_weights = {
        name: weights[name]
        for name, score in factor_scores.items()
        if score is not None and name in weights
    }

    total_weight = sum(available_weights.values())

    if total_weight <= 0:
        return 0, {}, {}

    normalized_weights = {
        name: weight / total_weight
        for name, weight in available_weights.items()
    }

    contributions = {
        name: round(
            float(factor_scores[name]) * normalized_weights[name],
            2,
        )
        for name in normalized_weights
    }

    final_score = round(sum(contributions.values()))

    return (
        max(0, min(100, final_score)),
        normalized_weights,
        contributions,
    )


def _risk_level(score: int) -> str:
    if score >= 75:
        return "critical"
    if score >= 50:
        return "high"
    if score >= 30:
        return "medium"
    return "low"


def _regional_exposure_diagnostics(
    matched_services: list[Any],
    region_index: Mapping[str, Any],
    regional_values: list[int],
) -> dict[str, Any]:
    services_without_region = 0
    services_with_missing_region_record = 0
    services_with_region_record = 0

    for service in matched_services:
        if isinstance(service, Mapping):
            region_id = service.get("region_id")
        else:
            region_id = getattr(service, "region_id", None)

        if region_id is None:
            services_without_region += 1
            continue

        region = region_index.get(str(region_id))

        if region is None:
            services_with_missing_region_record += 1
        else:
            services_with_region_record += 1

    if regional_values:
        reason = (
            "partial_coverage"
            if len(regional_values) < len(matched_services)
            else "available"
        )
    elif not matched_services:
        reason = "no_matching_affected_services"
    elif services_without_region == len(matched_services):
        reason = "service_region_not_assigned"
    elif (
        services_without_region
        + services_with_missing_region_record
        == len(matched_services)
    ):
        reason = "region_record_not_found"
    else:
        reason = "region_configuration_incomplete"

    return {
        "matched_affected_service_count": len(matched_services),
        "services_with_region_record_count": services_with_region_record,
        "services_without_region_count": services_without_region,
        "services_with_missing_region_record_count": (
            services_with_missing_region_record
        ),
        "services_with_assessable_region_count": len(regional_values),
        "unavailable_reason": reason,
    }


def assess_risk(
    incident: Any,
    services: list[Any] | None = None,
    regions: list[Any] | None = None,
) -> dict:
    """Calculate an explainable risk score using available tenant data."""

    inventory_context_supplied = (
        services is not None or regions is not None
    )

    services = services or []
    regions = regions or []

    unique_affected_names = {
        str(name).strip().casefold()
        for name in (getattr(incident, "affected_services", []) or [])
        if name is not None and str(name).strip()
    }

    service_index = {
        name.casefold(): service
        for service in services
        if (name := _service_name(service))
    }

    region_index = {
        str(_region_value(region, "id")): region
        for region in regions
        if _region_value(region, "id") is not None
    }

    matched_services = [
        service_index[name]
        for name in unique_affected_names
        if name in service_index
    ]

    severity_score = _severity_score(
        getattr(incident, "severity", "medium")
    )

    service_count = len(unique_affected_names)
    service_impact_score = min(service_count * 25, 100)

    rto_minutes = _minutes(
        getattr(incident, "rto_minutes", 0)
    )
    rpo_minutes = _minutes(
        getattr(incident, "rpo_minutes", 0)
    )

    rto_score = calculate_rto_pressure(rto_minutes)
    rpo_score = calculate_rpo_pressure(rpo_minutes)

    regional_exposure_diagnostics = None

    if not inventory_context_supplied:
        factor_scores = {
            "severity": severity_score,
            "service_impact": service_impact_score,
            "rto_pressure": rto_score,
            "rpo_pressure": rpo_score,
        }
        weights = LEGACY_WEIGHTS
        criticality_score = None
        regional_exposure_score = None

    else:
        criticality_values = [
            value
            for service in matched_services
            if (value := _service_criticality(service)) is not None
        ]

        criticality_score = (
            round(sum(criticality_values) / len(criticality_values))
            if criticality_values
            else None
        )

        regional_values = [
            value
            for service in matched_services
            if (
                value := _regional_exposure(
                    _region_for_service(service, region_index)
                )
            ) is not None
        ]

        regional_exposure_score = (
            round(sum(regional_values) / len(regional_values))
            if regional_values
            else None
        )

        regional_exposure_diagnostics = (
            _regional_exposure_diagnostics(
                matched_services,
                region_index,
                regional_values,
            )
        )

        factor_scores = {
            "severity": severity_score,
            "service_impact": service_impact_score,
            "service_criticality": criticality_score,
            "rto_pressure": rto_score,
            "rpo_pressure": rpo_score,
            "regional_exposure": regional_exposure_score,
        }
        weights = BASE_WEIGHTS

    final_score, applied_weights, contributions = _weighted_score(
        factor_scores,
        weights,
    )

    explanations = [
        f"Incident severity contributes a score of {severity_score}.",
        (
            f"{service_count} unique affected services produce "
            f"an impact score of {service_impact_score}."
        ),
        f"RTO of {rto_minutes} minutes produces a pressure score of {rto_score}.",
        f"RPO of {rpo_minutes} minutes produces a pressure score of {rpo_score}.",
    ]

    if inventory_context_supplied:
        if criticality_score is not None:
            explanations.append(
                f"Average affected-service criticality is {criticality_score}."
            )
        else:
            explanations.append(
                "Service criticality is unavailable for the affected inventory."
            )

        if regional_exposure_score is not None:
            explanations.append(
                f"Average configured regional exposure is {regional_exposure_score}."
            )
        else:
            reason = (
                regional_exposure_diagnostics["unavailable_reason"]
                if regional_exposure_diagnostics
                else "unknown"
            )
            explanations.append(
                "Regional exposure could not be calculated. "
                f"Reason: {reason}."
            )

    unavailable_factors = [
        name
        for name, score in factor_scores.items()
        if score is None
    ]

    return {
        "incident_id": str(getattr(incident, "id", "")),
        "risk_score": final_score,
        "risk_level": _risk_level(final_score),
        "factor_scores": factor_scores,
        "applied_weights": {
            name: round(weight, 4)
            for name, weight in applied_weights.items()
        },
        "weighted_contributions": contributions,
        "matched_service_count": len(matched_services),
        "unmatched_affected_service_count": (
            service_count - len(matched_services)
        ),
        "unavailable_factors": unavailable_factors,
        "regional_exposure_diagnostics": regional_exposure_diagnostics,
        "explanations": explanations,
        "risk_method": (
            "dynamic_inventory_aware_risk_v2"
            if inventory_context_supplied
            else "legacy_compatible_risk_v1"
        ),
        "score_interpretation": (
            "Heuristic decision-support score; not a measured failure "
            "probability or verified operational readiness assessment."
        ),
    }
