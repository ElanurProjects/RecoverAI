from app.domain.schemas import Severity


SEVERITY_SCORES = {
    Severity.LOW: 25,
    Severity.MEDIUM: 50,
    Severity.HIGH: 75,
    Severity.CRITICAL: 100,
}

WEIGHTS = {
    "severity": 0.35,
    "service_impact": 0.25,
    "rto_pressure": 0.20,
    "rpo_pressure": 0.20,
}


def calculate_rto_pressure(rto_minutes: int) -> int:
    if rto_minutes <= 15:
        return 100
    if rto_minutes <= 30:
        return 90
    if rto_minutes <= 60:
        return 75
    if rto_minutes <= 240:
        return 50
    if rto_minutes <= 720:
        return 25
    return 10


def calculate_rpo_pressure(rpo_minutes: int) -> int:
    if rpo_minutes == 0:
        return 100
    if rpo_minutes <= 5:
        return 90
    if rpo_minutes <= 15:
        return 75
    if rpo_minutes <= 60:
        return 50
    if rpo_minutes <= 240:
        return 25
    return 10


def assess_risk(incident) -> dict:
    severity_score = SEVERITY_SCORES[incident.severity]

    unique_services = set(incident.affected_services)
    service_count = len(unique_services)
    service_impact_score = min(service_count * 25, 100)

    rto_score = calculate_rto_pressure(incident.rto_minutes)
    rpo_score = calculate_rpo_pressure(incident.rpo_minutes)

    factor_scores = {
        "severity": severity_score,
        "service_impact": service_impact_score,
        "rto_pressure": rto_score,
        "rpo_pressure": rpo_score,
    }

    contributions = {
        name: round(score * WEIGHTS[name], 2)
        for name, score in factor_scores.items()
    }

    final_score = round(sum(contributions.values()))

    if final_score >= 75:
        level = "critical"
    elif final_score >= 50:
        level = "high"
    elif final_score >= 30:
        level = "medium"
    else:
        level = "low"

    explanations = [
        f"Severity contributes {severity_score} points before weighting.",
        f"{service_count} unique affected services produce an impact score of {service_impact_score}.",
        f"RTO of {incident.rto_minutes} minutes produces a pressure score of {rto_score}.",
        f"RPO of {incident.rpo_minutes} minutes produces a pressure score of {rpo_score}.",
    ]

    return {
        "incident_id": str(incident.id),
        "risk_score": final_score,
        "risk_level": level,
        "factor_scores": factor_scores,
        "weighted_contributions": contributions,
        "explanations": explanations,
    }
