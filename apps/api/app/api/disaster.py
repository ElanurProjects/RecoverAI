
# RecoverAI - Tenant-Aware Disaster Simulation
# Multi-Scenario Comparison and Regional Priority Consistency API

import math

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.database import get_db
from app.domain.models import User
from app.services.disaster_simulation import (
    simulate_disaster,
    simulate_region_outage,
)
from app.services.recovery_planner import TARGET_PRESSURE_METHOD
from app.schemas.disaster import (
    DisasterSimulationRequest as DisasterSimulationRequestSchema,
    RegionalOutageRequest as RegionalOutageRequestSchema,
    DisasterScenarioComparisonRequest as DisasterScenarioComparisonRequestSchema,
    DisasterSimulationResponse,
    RegionalOutageResponse,
    ScenarioComparisonResponse,
)


router = APIRouter(
    prefix="/disaster",
    tags=["Disaster Simulation"],
)


def _safe_list(value) -> list:
    return value if isinstance(value, list) else []


def _safe_dict(value) -> dict:
    return value if isinstance(value, dict) else {}


def _is_number(value) -> bool:
    if isinstance(value, bool):
        return False

    if not isinstance(value, (int, float)):
        return False

    return math.isfinite(float(value))


def _integer_metric(value, fallback: int = 0) -> int:
    """
    Return a non-negative integer metric.

    Invalid or negative values preserve the supplied fallback.
    This allows callers to use -1 as a missing-value sentinel.
    """

    if isinstance(value, bool):
        return fallback

    if isinstance(value, int):
        return value if value >= 0 else fallback

    return fallback


def _collect_target_pressure_assessments(
    result: dict,
) -> list[dict]:
    """
    Collect one target-pressure assessment per service.

    Sources are checked in priority order. All sources are inspected
    so an earlier source without scores does not hide valid assessments.

    Duplicate services are counted only once. The first valid
    assessment for a service takes precedence.
    """

    source_keys = (
        "service_risk_assessments",
        "affected_service_details",
        "recovery_sequence",
        "recovery_order",
    )

    assessments_by_service = {}

    for source_key in source_keys:
        source = _safe_list(result.get(source_key))

        for item in source:
            if not isinstance(item, dict):
                continue

            score = item.get("target_pressure_score")

            if not _is_number(score):
                continue

            service_name = (
                item.get("service")
                or item.get("service_name")
                or item.get("affected_service")
            )

            if not isinstance(service_name, str):
                continue

            service_name = service_name.strip()

            if not service_name:
                continue

            key = service_name.casefold()

            if key in assessments_by_service:
                continue

            normalized_score = max(
                0.0,
                min(100.0, float(score)),
            )

            level = item.get("target_pressure_level")

            if isinstance(level, str):
                level = level.strip().lower()
            else:
                level = None

            assessments_by_service[key] = {
                "service": service_name,
                "target_pressure_score": normalized_score,
                "target_pressure_level": level,
                "target_pressure_method": item.get(
                    "target_pressure_method",
                    TARGET_PRESSURE_METHOD,
                ),
                "rto_minutes": item.get("rto_minutes"),
                "rpo_minutes": item.get("rpo_minutes"),
                "rto_urgency": item.get("rto_urgency"),
                "rpo_urgency": item.get("rpo_urgency"),
            }

    return list(assessments_by_service.values())


def _target_pressure_metrics(result: dict) -> dict:
    """
    Calculate comparable RTO/RPO target-pressure metrics.

    These values represent configured objective urgency. They are
    not measured recovery performance or compliance results.
    """

    assessments = _collect_target_pressure_assessments(result)

    if not assessments:
        return {
            "target_pressure_assessment_count": 0,
            "average_target_pressure_score": None,
            "highest_target_pressure_score": None,
            "high_pressure_service_count": 0,
            "elevated_pressure_service_count": 0,
            "target_pressure_method": TARGET_PRESSURE_METHOD,
            "target_pressure_basis": "configured_rto_rpo_objectives",
        }

    scores = [
        item["target_pressure_score"]
        for item in assessments
    ]

    high_count = sum(
        1
        for item in assessments
        if item.get("target_pressure_level") == "high"
    )

    elevated_count = sum(
        1
        for item in assessments
        if item.get("target_pressure_level") == "elevated"
    )

    methods = [
        item.get("target_pressure_method")
        for item in assessments
        if item.get("target_pressure_method")
    ]

    method = methods[0] if methods else TARGET_PRESSURE_METHOD

    return {
        "target_pressure_assessment_count": len(assessments),
        "average_target_pressure_score": round(
            sum(scores) / len(scores),
            1,
        ),
        "highest_target_pressure_score": round(max(scores), 1),
        "high_pressure_service_count": high_count,
        "elevated_pressure_service_count": elevated_count,
        "target_pressure_method": method,
        "target_pressure_basis": "configured_rto_rpo_objectives",
    }


def _region_identity(item: dict) -> tuple[str | None, dict]:
    """
    Resolve region identity from a service or recovery item.

    Supports nested region metadata and flat region fields.
    Preserves regional priority values from nested region metadata.
    """

    region = _safe_dict(item.get("region"))

    if not region:
        region = _safe_dict(item.get("region_info"))

    region_id = (
        region.get("id")
        or region.get("region_id")
        or item.get("region_id")
    )

    region_name = (
        region.get("name")
        or item.get("region_name")
    )

    region_code = (
        region.get("code")
        or item.get("region_code")
    )

    if region_id is not None:
        identity = str(region_id)
    elif region_code:
        identity = f"code:{str(region_code).strip().casefold()}"
    elif region_name:
        identity = f"name:{str(region_name).strip().casefold()}"
    else:
        return None, region

    nested_priority_score = region.get("region_priority_score")
    if not _is_number(nested_priority_score):
        nested_priority_score = region.get("priority_score")

    flat_priority_score = item.get("region_priority_score")
    if not _is_number(flat_priority_score):
        flat_priority_score = item.get("priority_score")

    priority_score = (
        nested_priority_score
        if _is_number(nested_priority_score)
        else flat_priority_score
    )

    normalized_region = {
        "id": str(region_id) if region_id is not None else None,
        "name": region_name,
        "code": region_code,
        "status": region.get("status") or item.get("region_status"),
        "recovery_mode": (
            region.get("recovery_mode")
            or item.get("recovery_mode")
        ),
        "region_priority_score": priority_score,
        "priority_score": priority_score,
        "region_priority_level": (
            region.get("region_priority_level")
            or region.get("priority_level")
            or item.get("region_priority_level")
        ),
        "region_priority_rank": (
            region.get("region_priority_rank")
            or region.get("priority_rank")
            or item.get("region_priority_rank")
        ),
        "region_priority_components": (
            region.get("region_priority_components")
            or region.get("priority_components")
            or item.get("region_priority_components")
            or {}
        ),
        "region_priority_reasons": (
            region.get("region_priority_reasons")
            or region.get("priority_reasons")
            or item.get("region_priority_reasons")
            or []
        ),
    }

    return identity, normalized_region


def _collect_region_priority_metrics(result: dict) -> dict:
    """
    Aggregate service-level regional priority scores into regional
    averages and calculate regional priority coverage and spread.

    A region is counted once. Duplicate service entries are ignored.

    The spread is the difference between the highest and lowest
    assessed regional average. It is a consistency indicator, not
    an independent measure of regional failure probability.
    """

    source_keys = (
        "affected_service_details",
        "service_risk_assessments",
        "recovery_sequence",
        "recovery_order",
    )

    regions = {}

    for source_key in source_keys:
        for item in _safe_list(result.get(source_key)):
            if not isinstance(item, dict):
                continue

            identity, region_info = _region_identity(item)

            if identity is None:
                continue

            if identity not in regions:
                regions[identity] = {
                    "region": region_info,
                    "service_scores": {},
                }

            current = regions[identity]

            for field in (
                "id",
                "name",
                "code",
                "status",
                "recovery_mode",
                "region_priority_score",
                "priority_score",
                "region_priority_level",
                "region_priority_rank",
                "region_priority_components",
                "region_priority_reasons",
            ):
                if (
                    current["region"].get(field) in (None, {}, [])
                    and region_info.get(field) not in (None, {}, [])
                ):
                    current["region"][field] = region_info[field]

            service_name = (
                item.get("service")
                or item.get("service_name")
                or item.get("affected_service")
            )

            if not isinstance(service_name, str):
                service_name = (
                    f"{source_key}:{len(current['service_scores'])}"
                )

            service_key = service_name.strip().casefold()

            if not service_key:
                continue

            if service_key in current["service_scores"]:
                continue

            score = item.get("region_priority_score")

            if not _is_number(score):
                score = item.get("priority_score")

            if not _is_number(score):
                score = region_info.get("region_priority_score")

            if not _is_number(score):
                score = region_info.get("priority_score")

            if _is_number(score):
                current["service_scores"][service_key] = max(
                    0.0,
                    min(100.0, float(score)),
                )

    regional_assessments = []

    for identity, data in regions.items():
        scores = list(data["service_scores"].values())

        average_score = (
            round(sum(scores) / len(scores), 1)
            if scores
            else None
        )

        highest_score = (
            round(max(scores), 1)
            if scores
            else None
        )

        region_data = data["region"]

        regional_assessments.append({
            "region_id": region_data.get("id"),
            "region_name": region_data.get("name"),
            "region_code": region_data.get("code"),
            "region_status": region_data.get("status"),
            "recovery_mode": region_data.get("recovery_mode"),
            "assigned_service_count": len(data["service_scores"]),
            "average_region_priority_score": average_score,
            "highest_region_priority_score": highest_score,
            "region_priority_level": region_data.get(
                "region_priority_level"
            ),
            "region_priority_rank": region_data.get(
                "region_priority_rank"
            ),
            "region_priority_components": _safe_dict(
                region_data.get("region_priority_components")
            ),
            "region_priority_reasons": _safe_list(
                region_data.get("region_priority_reasons")
            ),
        })

    assessed_regions = [
        item
        for item in regional_assessments
        if item["average_region_priority_score"] is not None
    ]

    assigned_region_count = len(regional_assessments)
    assessed_region_count = len(assessed_regions)

    regional_average_scores = [
        item["average_region_priority_score"]
        for item in assessed_regions
    ]

    if regional_average_scores:
        average_priority = round(
            sum(regional_average_scores)
            / len(regional_average_scores),
            1,
        )

        highest_priority = round(
            max(regional_average_scores),
            1,
        )

        lowest_priority = round(
            min(regional_average_scores),
            1,
        )

        priority_spread = round(
            highest_priority - lowest_priority,
            1,
        )
    else:
        average_priority = None
        highest_priority = None
        priority_spread = None

    coverage_percent = (
        round(
            assessed_region_count / assigned_region_count * 100,
            1,
        )
        if assigned_region_count
        else None
    )

    regional_assessments.sort(
        key=lambda item: (
            item["average_region_priority_score"] is not None,
            item["average_region_priority_score"] or -1,
        ),
        reverse=True,
    )

    return {
        "assigned_region_count": assigned_region_count,
        "region_priority_assessment_count": assessed_region_count,
        "region_priority_coverage_percent": coverage_percent,
        "average_region_priority_score": average_priority,
        "highest_region_priority_score": highest_priority,
        "region_priority_consistency_spread": priority_spread,
        "region_priority_consistency_basis": (
            "range_of_assessed_regional_average_service_priority_scores"
        ),
        "regional_priority_assessments": regional_assessments,
    }


def _scenario_metrics(result: dict) -> dict:
    """
    Extract comparable service, regional, recovery and target-pressure
    metrics. Cross-region impact is only applicable to regional outages.
    """

    affected_details = _safe_list(
        result.get("affected_service_details")
    )

    aggregated_impact = _safe_dict(
        result.get("aggregated_impact")
    )

    impacted_regions = _safe_list(
        result.get("impacted_regions")
    )

    region_summary = _safe_dict(
        result.get("region_impact_summary")
    )

    recovery_sequence = _safe_list(
        result.get("recovery_sequence")
        or result.get("recovery_order")
    )

    failed_services = _safe_list(
        result.get("regional_failed_services")
        or result.get("failed_services")
        or result.get("initial_failed_services")
    )

    affected_count = _integer_metric(
        result.get("affected_count"),
        fallback=-1,
    )

    if affected_count < 0:
        affected_count = _integer_metric(
            result.get("affected_service_count"),
            fallback=-1,
        )

    if affected_count < 0:
        affected_count = _integer_metric(
            aggregated_impact.get("affected_service_count"),
            fallback=-1,
        )

    if affected_count < 0:
        affected_count = len(affected_details)

    impacted_region_count = _integer_metric(
        result.get("impacted_region_count"),
        fallback=-1,
    )

    if impacted_region_count < 0:
        impacted_region_count = _integer_metric(
            region_summary.get("impacted_region_count"),
            fallback=-1,
        )

    if impacted_region_count < 0:
        impacted_region_count = len(impacted_regions)

    failed_region_service_count = _integer_metric(
        region_summary.get("failed_region_service_count"),
        fallback=0,
    )

    cross_region_affected_count = _integer_metric(
        region_summary.get("cross_region_affected_count"),
        fallback=0,
    )

    unassigned_affected_count = _integer_metric(
        region_summary.get("unassigned_affected_service_count"),
        fallback=0,
    )

    assigned_affected_count = _integer_metric(
        region_summary.get("assigned_affected_service_count"),
        fallback=-1,
    )

    if assigned_affected_count < 0:
        assigned_affected_count = max(
            0,
            affected_count - unassigned_affected_count,
        )

    cross_region_applicable = bool(
        region_summary.get(
            "cross_region_count_applicable",
            result.get("scenario") == "regional_outage",
        )
    )

    cycle_detected = bool(
        result.get("cycle_detected", False)
    )

    recovery_blocked = bool(
        result.get("status") == "simulation_blocked"
        or result.get("recovery_blocked", False)
        or cycle_detected
    )

    target_pressure = _target_pressure_metrics(result)
    regional_priority = _collect_region_priority_metrics(result)

    return {
        "status": result.get("status", "simulated"),
        "failed_service_count": len(failed_services),
        "affected_service_count": affected_count,
        "impacted_region_count": impacted_region_count,
        "recovery_step_count": len(recovery_sequence),
        "failed_region_service_count": failed_region_service_count,
        "assigned_affected_service_count": assigned_affected_count,
        "cross_region_affected_count": cross_region_affected_count,
        "cross_region_count_applicable": cross_region_applicable,
        "unassigned_affected_service_count": unassigned_affected_count,
        "cycle_detected": cycle_detected,
        "recovery_blocked": recovery_blocked,
        **target_pressure,
        **regional_priority,
    }


def _compare_scenario_results(
    scenario_results: list[dict],
) -> dict:
    """
    Build a neutral comparison of valid scenario results.

    A blocked scenario remains valid for impact comparison.
    Invalid scenarios are excluded from metric comparisons.
    """

    valid_results = [
        item
        for item in scenario_results
        if item.get("status") != "invalid_scenario"
        and isinstance(item.get("metrics"), dict)
    ]

    if not valid_results:
        return {
            "scenario_count": len(scenario_results),
            "valid_scenario_count": 0,
            "invalid_scenario_count": len(scenario_results),
            "comparison_available": False,
            "message": (
                "No valid scenarios were available for comparison."
            ),
            "scenarios": [],
        }

    comparisons = []

    for item in valid_results:
        metrics = item["metrics"]

        comparisons.append({
            "name": item["name"],
            "scenario_type": item["scenario_type"],
            "failed_services": item["failed_services"],
            "region_id": item["region_id"],
            **metrics,
        })

    highest_impact = max(
        comparisons,
        key=lambda item: (
            item["affected_service_count"],
            item["impacted_region_count"],
        ),
    )

    most_recovery_steps = max(
        comparisons,
        key=lambda item: item["recovery_step_count"],
    )

    blocked_scenarios = [
        item["name"]
        for item in comparisons
        if item["recovery_blocked"]
    ]

    regional_scenarios = [
        item
        for item in comparisons
        if (
            item["scenario_type"] == "regional_outage"
            and item["cross_region_count_applicable"]
        )
    ]

    highest_cross_region_impact = (
        max(
            regional_scenarios,
            key=lambda item: item["cross_region_affected_count"],
        )
        if regional_scenarios
        else None
    )

    pressure_scenarios = [
        item
        for item in comparisons
        if (
            item["average_target_pressure_score"] is not None
            and item["highest_target_pressure_score"] is not None
            and item["target_pressure_assessment_count"] > 0
        )
    ]

    highest_average_target_pressure = (
        max(
            pressure_scenarios,
            key=lambda item: (
                item["average_target_pressure_score"],
                item["target_pressure_assessment_count"],
            ),
        )
        if pressure_scenarios
        else None
    )

    highest_single_target_pressure = (
        max(
            pressure_scenarios,
            key=lambda item: (
                item["highest_target_pressure_score"],
                item["average_target_pressure_score"],
            ),
        )
        if pressure_scenarios
        else None
    )

    regional_priority_scenarios = [
        item
        for item in comparisons
        if (
            item["region_priority_assessment_count"] > 0
            and item["average_region_priority_score"] is not None
        )
    ]

    highest_average_region_priority = (
        max(
            regional_priority_scenarios,
            key=lambda item: (
                item["average_region_priority_score"],
                item["region_priority_assessment_count"],
            ),
        )
        if regional_priority_scenarios
        else None
    )

    highest_single_region_priority = (
        max(
            regional_priority_scenarios,
            key=lambda item: (
                item["highest_region_priority_score"],
                item["average_region_priority_score"],
            ),
        )
        if regional_priority_scenarios
        else None
    )

    widest_region_priority_spread = (
        max(
            regional_priority_scenarios,
            key=lambda item: item["region_priority_consistency_spread"],
        )
        if regional_priority_scenarios
        and all(
            item["region_priority_consistency_spread"] is not None
            for item in regional_priority_scenarios
        )
        else None
    )

    return {
        "scenario_count": len(scenario_results),
        "valid_scenario_count": len(valid_results),
        "invalid_scenario_count": (
            len(scenario_results) - len(valid_results)
        ),
        "comparison_available": True,

        "highest_service_impact_scenario": highest_impact["name"],
        "highest_service_impact_count": (
            highest_impact["affected_service_count"]
        ),

        "most_recovery_steps_scenario": most_recovery_steps["name"],
        "most_recovery_steps": (
            most_recovery_steps["recovery_step_count"]
        ),

        "highest_cross_region_impact_scenario": (
            highest_cross_region_impact["name"]
            if highest_cross_region_impact
            else None
        ),
        "highest_cross_region_impact_count": (
            highest_cross_region_impact["cross_region_affected_count"]
            if highest_cross_region_impact
            else None
        ),

        "highest_average_target_pressure_scenario": (
            highest_average_target_pressure["name"]
            if highest_average_target_pressure
            else None
        ),
        "highest_average_target_pressure_score": (
            highest_average_target_pressure[
                "average_target_pressure_score"
            ]
            if highest_average_target_pressure
            else None
        ),

        "highest_single_target_pressure_scenario": (
            highest_single_target_pressure["name"]
            if highest_single_target_pressure
            else None
        ),
        "highest_single_target_pressure_score": (
            highest_single_target_pressure[
                "highest_target_pressure_score"
            ]
            if highest_single_target_pressure
            else None
        ),

        "highest_average_region_priority_scenario": (
            highest_average_region_priority["name"]
            if highest_average_region_priority
            else None
        ),
        "highest_average_region_priority_score": (
            highest_average_region_priority[
                "average_region_priority_score"
            ]
            if highest_average_region_priority
            else None
        ),

        "highest_single_region_priority_scenario": (
            highest_single_region_priority["name"]
            if highest_single_region_priority
            else None
        ),
        "highest_single_region_priority_score": (
            highest_single_region_priority[
                "highest_region_priority_score"
            ]
            if highest_single_region_priority
            else None
        ),

        "widest_region_priority_spread_scenario": (
            widest_region_priority_spread["name"]
            if widest_region_priority_spread
            else None
        ),
        "widest_region_priority_spread": (
            widest_region_priority_spread[
                "region_priority_consistency_spread"
            ]
            if widest_region_priority_spread
            else None
        ),

        "scenarios_with_blocked_recovery_order": blocked_scenarios,
        "scenarios": comparisons,

        "comparison_basis": [
            "Failed service count",
            "Affected service count",
            "Impacted region count",
            "Failed-region service count",
            "Cross-region affected service count",
            "Unassigned affected service count",
            "Recovery step count",
            "Average and highest configured RTO/RPO target pressure",
            "High and elevated target-pressure service counts",
            "Regional priority assessment coverage",
            "Average and highest regional priority scores",
            "Spread between assessed regional average priority scores",
            "Dependency cycle and recovery blocking status",
        ],

        "target_pressure_method": TARGET_PRESSURE_METHOD,

        "regional_priority_method": (
            "Average available service-level region priority scores "
            "within each region, followed by comparison of regional "
            "averages."
        ),

        "limitations": [
            "Comparison uses the tenant's configured service and region inventory.",
            "Target pressure is calculated only where service-level target-pressure scores are available.",
            "Average target pressure is calculated across assessed services, not all tenant services.",
            "RTO and RPO values are configured objectives, not measured recovery results.",
            "Regional priority scores are included only when supplied by the simulation result.",
            "Regional priority coverage reflects regions represented in the available affected-service and recovery data.",
            "Regional priority spread is the range of assessed regional average service-priority scores; it is not a failure probability.",
            "A missing regional priority score is not interpreted as zero.",
            "Results are scenario simulations, not production measurements.",
            "No live infrastructure or cloud telemetry is inspected.",
            "No failover or recovery operation is executed.",
            "Alternate-region capacity and replication health are not verified.",
            "Cross-region impact is applicable only to regional outage scenarios.",
            "A larger impact count or priority score does not establish a higher real-world failure probability.",
        ],
    }


@router.post(
    "/simulate",
    response_model=DisasterSimulationResponse,
    status_code=status.HTTP_200_OK,
)
def run_disaster_simulation(
    request: DisasterSimulationRequestSchema,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = simulate_disaster(
        db=db,
        tenant_id=current_user.tenant_id,
        failed_services=request.failed_services,
    )

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one non-empty failed service is required.",
        )

    if result.get("status") == "invalid_scenario":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=result,
        )

    return result


@router.post(
    "/simulate-region",
    response_model=RegionalOutageResponse,
    status_code=status.HTTP_200_OK,
)
def run_regional_outage_simulation(
    request: RegionalOutageRequestSchema,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = simulate_region_outage(
        db=db,
        tenant_id=current_user.tenant_id,
        region_id=request.region_id,
    )

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Region not found in the current tenant.",
        )

    if result.get("status") == "invalid_scenario":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=result,
        )

    return result


@router.post(
    "/compare",
    response_model=ScenarioComparisonResponse,
    status_code=status.HTTP_200_OK,
)
def compare_disaster_scenarios(
    request: DisasterScenarioComparisonRequestSchema,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Compare service-failure and regional-outage scenarios.

    Each scenario is simulated independently against the same tenant.
    No infrastructure changes or recovery operations are performed.
    """

    scenario_names = [
        scenario.name.strip().casefold()
        for scenario in request.scenarios
    ]

    if any(not name for name in scenario_names):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Scenario names cannot be empty.",
        )

    if len(scenario_names) != len(set(scenario_names)):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Scenario names must be unique.",
        )

    scenario_results = []

    for scenario in request.scenarios:
        has_services = scenario.failed_services is not None
        has_region = scenario.region_id is not None

        if has_services == has_region:
            scenario_results.append({
                "name": scenario.name.strip(),
                "scenario_type": "invalid",
                "failed_services": [],
                "region_id": (
                    str(scenario.region_id)
                    if scenario.region_id
                    else None
                ),
                "status": "invalid_scenario",
                "error": (
                    "Provide exactly one of failed_services or region_id."
                ),
                "metrics": None,
                "simulation": None,
            })
            continue

        if has_services:
            normalized_services = list(
                dict.fromkeys(
                    service.strip()
                    for service in scenario.failed_services or []
                    if isinstance(service, str) and service.strip()
                )
            )

            if not normalized_services:
                scenario_results.append({
                    "name": scenario.name.strip(),
                    "scenario_type": "service_failure",
                    "failed_services": [],
                    "region_id": None,
                    "status": "invalid_scenario",
                    "error": (
                        "No valid failed service names were provided."
                    ),
                    "metrics": None,
                    "simulation": None,
                })
                continue

            result = simulate_disaster(
                db=db,
                tenant_id=current_user.tenant_id,
                failed_services=normalized_services,
            )

            scenario_type = "service_failure"
            region_id = None
            reported_failed_services = normalized_services

        else:
            result = simulate_region_outage(
                db=db,
                tenant_id=current_user.tenant_id,
                region_id=scenario.region_id,
            )

            scenario_type = "regional_outage"
            region_id = str(scenario.region_id)
            reported_failed_services = []

        if result is None:
            scenario_results.append({
                "name": scenario.name.strip(),
                "scenario_type": scenario_type,
                "failed_services": reported_failed_services,
                "region_id": region_id,
                "status": "invalid_scenario",
                "error": "The simulation did not return a result.",
                "metrics": None,
                "simulation": None,
            })
            continue

        if result.get("status") == "invalid_scenario":
            scenario_results.append({
                "name": scenario.name.strip(),
                "scenario_type": scenario_type,
                "failed_services": reported_failed_services,
                "region_id": region_id,
                "status": "invalid_scenario",
                "error": result.get(
                    "message",
                    "The scenario could not be simulated.",
                ),
                "metrics": None,
                "simulation": result,
            })
            continue

        metrics = _scenario_metrics(result)

        if scenario_type == "regional_outage":
            reported_failed_services = _safe_list(
                result.get("regional_failed_services")
                or result.get("failed_services")
                or result.get("initial_failed_services")
            )

        scenario_results.append({
            "name": scenario.name.strip(),
            "scenario_type": scenario_type,
            "failed_services": reported_failed_services,
            "region_id": region_id,
            "status": result.get("status", "simulated"),
            "error": None,
            "metrics": metrics,
            "simulation": result,
        })

    comparison = _compare_scenario_results(scenario_results)

    if not comparison["comparison_available"]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": (
                    "No valid disaster scenarios could be compared."
                ),
                "results": scenario_results,
            },
        )

    return {
        "tenant_id": current_user.tenant_id,
        "status": "comparison_generated",
        "execution_mode": "simulation_only",
        "scenario_results": scenario_results,
        "comparison": comparison,
        "infrastructure_modified": False,
        "failover_executed": False,
        "recovery_executed": False,
    }
