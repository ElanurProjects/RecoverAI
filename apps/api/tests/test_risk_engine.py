from types import SimpleNamespace
from uuid import uuid4

from app.domain.schemas import Severity
from app.services.risk_engine import assess_risk


def create_test_incident():
    return SimpleNamespace(
        id=uuid4(),
        severity=Severity.CRITICAL,
        affected_services=[
            "postgresql",
            "customer-api",
            "payment-service",
        ],
        rto_minutes=30,
        rpo_minutes=5,
    )


def test_critical_incident_risk_score():
    incident = create_test_incident()

    result = assess_risk(incident)

    assert result["risk_score"] == 90
    assert result["risk_level"] == "critical"


def test_risk_factor_scores():
    incident = create_test_incident()

    result = assess_risk(incident)

    assert result["factor_scores"] == {
        "severity": 100,
        "service_impact": 75,
        "rto_pressure": 90,
        "rpo_pressure": 90,
    }


def test_weighted_contributions():
    incident = create_test_incident()

    result = assess_risk(incident)

    assert result["weighted_contributions"] == {
        "severity": 35.0,
        "service_impact": 18.75,
        "rto_pressure": 18.0,
        "rpo_pressure": 18.0,
    }
