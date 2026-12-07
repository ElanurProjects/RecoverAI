from types import SimpleNamespace
from uuid import uuid4

from app.domain.schemas import Severity
from app.services.recovery_engine import generate_recovery_recommendations


def create_test_incident():
    return SimpleNamespace(
        id=uuid4(),
        severity=Severity.CRITICAL,
        affected_services=[
            "postgresql",
            "customer-api",
            "payment-service",
        ],
    )


def create_test_risk():
    return {
        "risk_score": 90,
        "risk_level": "critical",
    }


def test_critical_incident_generates_five_recommendations():
    incident = create_test_incident()

    result = generate_recovery_recommendations(
        incident,
        create_test_risk(),
    )

    assert result["recommendation_count"] == 5
    assert len(result["recommendations"]) == 5


def test_database_recovery_recommendations_exist():
    incident = create_test_incident()

    result = generate_recovery_recommendations(
        incident,
        create_test_risk(),
    )

    actions = [
        item["action"]
        for item in result["recommendations"]
    ]

    assert "Verify database backup availability" in actions
    assert "Verify database backup availability" in actions


def test_recovery_is_recommendation_only():
    incident = create_test_incident()

    result = generate_recovery_recommendations(
        incident,
        create_test_risk(),
    )

    assert result["execution_mode"] == "recommendation_only"
    assert result["risk_level"] == "critical"
