
# RecoverAI - Tenant-Aware Assessment and Recovery Report API

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.database import get_db
from app.domain.models import User, AuditLog
from app.services.assessment_report import generate_resilience_report
from app.services.pdf_report import build_resilience_pdf
from app.services.recovery_report import generate_incident_recovery_report
from app.schemas.recovery import IncidentRecoveryReportResponse
from app.services.recovery_pdf_report import build_recovery_plan_pdf
from app.services.recovery_planner import (
    REGIONAL_PRIORITY_METHOD,
    TARGET_PRESSURE_METHOD,
)


router = APIRouter(
    prefix="/reports",
    tags=["Assessment and Recovery Reports"],
)


def _safe_dict(value) -> dict:
    return value if isinstance(value, dict) else {}


def _safe_list(value) -> list:
    return value if isinstance(value, list) else []


def _is_number(value) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
    )


def _get_report_sections(report: dict) -> dict:
    plan = _safe_dict(report.get("recovery_plan"))

    risk = _safe_dict(
        report.get("risk_assessment")
        or plan.get("risk_assessment")
    )

    ordering = _safe_dict(
        report.get("recovery_ordering")
        or plan.get("recovery_ordering")
    )

    region_summary = _safe_dict(
        report.get("region_summary")
        or plan.get("region_summary")
    )

    regional_priority_summary = _safe_dict(
        report.get("regional_priority_summary")
        or plan.get("regional_priority_summary")
    )

    target_pressure_summary = _safe_dict(
        report.get("target_pressure_summary")
        or plan.get("target_pressure_summary")
    )

    service_risks = (
        report.get("service_risk_assessments")
        or plan.get("service_risk_assessments")
        or []
    )

    service_risks = [
        item
        for item in _safe_list(service_risks)
        if isinstance(item, dict)
    ]

    return {
        "plan": plan,
        "risk": risk,
        "ordering": ordering,
        "region_summary": region_summary,
        "regional_priority_summary": regional_priority_summary,
        "target_pressure_summary": target_pressure_summary,
        "service_risks": service_risks,
    }


def _recovery_audit_details(report: dict) -> dict:
    sections = _get_report_sections(report)

    plan = sections["plan"]
    risk = sections["risk"]
    ordering = sections["ordering"]
    region_summary = sections["region_summary"]
    regional_priority_summary = sections[
        "regional_priority_summary"
    ]
    target_pressure_summary = sections[
        "target_pressure_summary"
    ]
    service_risks = sections["service_risks"]

    highest_service_risk = max(
        service_risks,
        key=lambda item: (
            item.get("service_risk_score")
            if _is_number(item.get("service_risk_score"))
            else -1
        ),
        default=None,
    )

    regional_priority_available = bool(
        regional_priority_summary.get(
            "available",
            regional_priority_summary.get(
                "assessment_count",
                0,
            ) > 0,
        )
    )

    return {
        "report_id": report.get("report_id"),
        "incident_id": (
            _safe_dict(report.get("incident")).get("id")
            or report.get("incident_id")
        ),
        "failed_service": (
            plan.get("failed_service")
            or report.get("failed_service")
        ),

        "risk_score": (
            risk.get("risk_score")
            if risk.get("risk_score") is not None
            else plan.get("risk_score")
        ),
        "risk_level": (
            risk.get("risk_level")
            or plan.get("risk_level")
        ),

        "recovery_steps": plan.get(
            "total_steps",
            len(_safe_list(plan.get("recovery_plan"))),
        ),
        "service_risk_assessment_count": len(service_risks),

        "highest_service_risk_score": (
            highest_service_risk.get("service_risk_score")
            if highest_service_risk
            else None
        ),
        "highest_service_risk_level": (
            highest_service_risk.get("service_risk_level")
            if highest_service_risk
            else None
        ),
        "highest_risk_service": (
            highest_service_risk.get("service")
            if highest_service_risk
            else None
        ),

        "region_count": region_summary.get(
            "region_count",
            len(_safe_list(region_summary.get("regions"))),
        ),
        "assigned_service_count": region_summary.get(
            "assigned_service_count",
            sum(
                item.get("service_count", 0)
                for item in _safe_list(region_summary.get("regions"))
                if isinstance(item, dict)
            ),
        ),
        "unassigned_service_count": region_summary.get(
            "unassigned_service_count",
            0,
        ),
        "unassigned_services": region_summary.get(
            "unassigned_services",
            [],
        ),
        "regions": _safe_list(region_summary.get("regions")),

        "regional_priority_summary": regional_priority_summary,
        "regional_priority_method": (
            report.get("regional_priority_method")
            or plan.get("regional_priority_method")
            or regional_priority_summary.get("method")
            or REGIONAL_PRIORITY_METHOD
        ),
        "regional_priority_available": regional_priority_available,
        "regional_priority_assessment_count": (
            regional_priority_summary.get("assessment_count", 0)
        ),
        "average_region_priority_score": (
            regional_priority_summary.get(
                "average_region_priority_score"
            )
        ),
        "highest_region_priority_score": (
            regional_priority_summary.get(
                "highest_region_priority_score"
            )
        ),
        "highest_priority_region": (
            regional_priority_summary.get("highest_priority_region")
        ),
        "priority_level_counts": _safe_dict(
            regional_priority_summary.get("priority_level_counts")
        ),
        "regional_priority_assessments": _safe_list(
            regional_priority_summary.get(
                "regional_priority_assessments"
            )
        ),
        "regional_priority_readiness_verified": (
            regional_priority_summary.get(
                "readiness_verified",
                False,
            )
        ),

        "target_pressure_summary": target_pressure_summary,
        "target_pressure_method": (
            report.get("target_pressure_method")
            or plan.get("target_pressure_method")
            or target_pressure_summary.get("method")
            or TARGET_PRESSURE_METHOD
        ),

        "risk_method": (
            report.get("risk_method")
            or plan.get("risk_method")
        ),
        "priority_method": (
            report.get("priority_method")
            or plan.get("priority_method")
        ),
        "recovery_ordering_method": (
            ordering.get("method")
            or plan.get("ordering_method")
        ),
        "recovery_ordering_status": ordering.get(
            "status",
            "recovery_order_blocked"
            if plan.get("cycle_detected")
            else "dependency_safe",
        ),
        "cycle_detected": ordering.get(
            "cycle_detected",
            plan.get("cycle_detected", False),
        ),
        "blocked_services": (
            ordering.get("blocked_services")
            or plan.get("blocked_services")
            or []
        ),
        "plan_status": plan.get("status"),
        "execution_mode": (
            report.get("execution_mode")
            or plan.get("execution_mode")
            or "recommendation_only"
        ),
        "infrastructure_modified": False,
        "failover_executed": False,
        "recovery_executed": False,
        "format": "pdf",
    }


def _history_response(record: AuditLog) -> dict:
    details = _safe_dict(record.details)

    return {
        "audit_id": str(record.id),
        "incident_id": record.resource_id,
        "report_id": details.get("report_id"),
        "failed_service": details.get("failed_service"),

        "risk_score": details.get("risk_score"),
        "risk_level": details.get("risk_level"),
        "recovery_steps": details.get("recovery_steps"),

        "service_risk_assessment_count": details.get(
            "service_risk_assessment_count"
        ),
        "highest_service_risk_score": details.get(
            "highest_service_risk_score"
        ),
        "highest_service_risk_level": details.get(
            "highest_service_risk_level"
        ),
        "highest_risk_service": details.get(
            "highest_risk_service"
        ),

        "region_count": details.get("region_count", 0),
        "assigned_service_count": details.get(
            "assigned_service_count",
            0,
        ),
        "unassigned_service_count": details.get(
            "unassigned_service_count",
            0,
        ),
        "unassigned_services": details.get(
            "unassigned_services",
            [],
        ),
        "regions": details.get("regions", []),

        "regional_priority_summary": details.get(
            "regional_priority_summary",
            {},
        ),
        "regional_priority_method": details.get(
            "regional_priority_method"
        ),
        "regional_priority_available": details.get(
            "regional_priority_available",
            False,
        ),
        "regional_priority_assessment_count": details.get(
            "regional_priority_assessment_count",
            0,
        ),
        "average_region_priority_score": details.get(
            "average_region_priority_score"
        ),
        "highest_region_priority_score": details.get(
            "highest_region_priority_score"
        ),
        "highest_priority_region": details.get(
            "highest_priority_region"
        ),
        "priority_level_counts": details.get(
            "priority_level_counts",
            {},
        ),
        "regional_priority_assessments": details.get(
            "regional_priority_assessments",
            [],
        ),
        "regional_priority_readiness_verified": details.get(
            "regional_priority_readiness_verified",
            False,
        ),

        "target_pressure_summary": details.get(
            "target_pressure_summary",
            {},
        ),
        "target_pressure_method": details.get(
            "target_pressure_method"
        ),

        "risk_method": details.get("risk_method"),
        "priority_method": details.get("priority_method"),
        "recovery_ordering_method": details.get(
            "recovery_ordering_method"
        ),
        "recovery_ordering_status": details.get(
            "recovery_ordering_status"
        ),
        "cycle_detected": details.get("cycle_detected"),
        "blocked_services": details.get("blocked_services"),
        "plan_status": details.get("plan_status"),
        "execution_mode": details.get("execution_mode"),
        "infrastructure_modified": details.get(
            "infrastructure_modified",
            False,
        ),
        "failover_executed": details.get(
            "failover_executed",
            False,
        ),
        "recovery_executed": details.get(
            "recovery_executed",
            False,
        ),
        "recreated": details.get("recreated", False),
        "recreation_basis": details.get("recreation_basis"),
        "source_audit_id": details.get("source_audit_id"),
        "format": details.get("format"),
        "created_at": (
            record.created_at.isoformat()
            if record.created_at
            else None
        ),
    }


@router.get("/resilience")
def get_resilience_report(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return generate_resilience_report(
        db=db,
        tenant_id=current_user.tenant_id,
    )


@router.get("/resilience/pdf")
def download_resilience_report(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    report = generate_resilience_report(
        db=db,
        tenant_id=current_user.tenant_id,
    )

    pdf_buffer = build_resilience_pdf(
        db=db,
        tenant_id=current_user.tenant_id,
    )

    executive_summary = _safe_dict(
        report.get("executive_summary")
    )
    region_summary = _safe_dict(
        report.get("region_risk_summary")
    )

    audit_entry = AuditLog(
        user_id=current_user.id,
        tenant_id=current_user.tenant_id,
        action="resilience_report_generated",
        resource_type="resilience_report",
        resource_id=report["report_id"],
        details={
            "format": "pdf",
            "report_type": "tenant_resilience_assessment",
            "report_id": report["report_id"],
            "service_count": executive_summary.get(
                "service_count",
                0,
            ),
            "dependency_count": executive_summary.get(
                "dependency_count",
                0,
            ),
            "region_count": executive_summary.get(
                "region_count",
                region_summary.get("region_count", 0),
            ),
            "assigned_service_count": executive_summary.get(
                "assigned_service_count",
                region_summary.get("assigned_service_count", 0),
            ),
            "unassigned_service_count": executive_summary.get(
                "unassigned_service_count",
                region_summary.get("unassigned_service_count", 0),
            ),
            "average_region_priority_score": (
                region_summary.get("average_region_priority_score")
            ),
            "highest_priority_region": (
                region_summary.get("highest_priority_region")
            ),
            "regional_priority_assessments": _safe_list(
                region_summary.get("regional_priority_assessments")
            ),
        },
    )

    db.add(audit_entry)

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    return StreamingResponse(
        pdf_buffer,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                'attachment; filename="RecoverAI-Resilience-Assessment.pdf"'
            )
        },
    )


@router.get("/recovery/history")
def get_recovery_report_history(
    incident_id: UUID | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    filters = [
        AuditLog.tenant_id == current_user.tenant_id,
        AuditLog.action.in_([
            "recovery_report_generated",
            "recovery_report_recreated",
        ]),
        AuditLog.resource_type == "recovery_report",
    ]

    if incident_id:
        filters.append(
            AuditLog.resource_id == str(incident_id)
        )

    count_statement = (
        select(func.count())
        .select_from(AuditLog)
        .where(*filters)
    )

    total = db.execute(count_statement).scalar_one()

    statement = (
        select(AuditLog)
        .where(*filters)
        .order_by(AuditLog.created_at.desc())
        .offset(offset)
        .limit(limit)
    )

    records = db.execute(statement).scalars().all()

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "reports": [
            _history_response(record)
            for record in records
        ],
    }


@router.get("/recovery/history/{audit_id}/pdf")
def recreate_recovery_report_pdf(
    audit_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    statement = select(AuditLog).where(
        AuditLog.id == audit_id,
        AuditLog.tenant_id == current_user.tenant_id,
        AuditLog.action.in_([
            "recovery_report_generated",
            "recovery_report_recreated",
        ]),
        AuditLog.resource_type == "recovery_report",
    )

    history_record = db.execute(
        statement
    ).scalar_one_or_none()

    if history_record is None:
        raise HTTPException(
            status_code=404,
            detail="Recovery report history record not found.",
        )

    details = _safe_dict(history_record.details)
    failed_service = details.get("failed_service")
    incident_id = history_record.resource_id

    if not failed_service or not incident_id:
        raise HTTPException(
            status_code=409,
            detail=(
                "The history record does not contain enough information "
                "to recreate the report."
            ),
        )

    try:
        parsed_incident_id = UUID(str(incident_id))
    except (ValueError, TypeError) as exc:
        raise HTTPException(
            status_code=409,
            detail=(
                "The incident reference in this history record is invalid."
            ),
        ) from exc

    report = generate_incident_recovery_report(
        db=db,
        tenant_id=current_user.tenant_id,
        incident_id=parsed_incident_id,
        failed_service=failed_service,
    )

    if report is None:
        raise HTTPException(
            status_code=404,
            detail=(
                "The incident or recovery service is no longer available."
            ),
        )

    pdf_buffer = build_recovery_plan_pdf(report)

    audit_details = _recovery_audit_details(report)
    audit_details.update({
        "source_audit_id": str(history_record.id),
        "source_report_id": details.get("report_id"),
        "recreated": True,
        "recreation_basis": (
            "current_tenant_inventory_and_configuration"
        ),
    })

    audit_entry = AuditLog(
        user_id=current_user.id,
        tenant_id=current_user.tenant_id,
        action="recovery_report_recreated",
        resource_type="recovery_report",
        resource_id=str(parsed_incident_id),
        details=audit_details,
    )

    db.add(audit_entry)

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    filename = f'{report["report_id"]}-recreated.pdf'

    return StreamingResponse(
        pdf_buffer,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        },
    )


@router.get("/incidents/{incident_id}/recovery", response_model=IncidentRecoveryReportResponse)
def get_incident_recovery_report(
    incident_id: UUID,
    failed_service: str = Query(min_length=2, max_length=150),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    report = generate_incident_recovery_report(
        db=db,
        tenant_id=current_user.tenant_id,
        incident_id=incident_id,
        failed_service=failed_service,
    )

    if report is None:
        raise HTTPException(
            status_code=404,
            detail="Incident or recovery service was not found.",
        )

    return report


@router.get("/incidents/{incident_id}/recovery/pdf")
def download_incident_recovery_report(
    incident_id: UUID,
    failed_service: str = Query(min_length=2, max_length=150),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    report = generate_incident_recovery_report(
        db=db,
        tenant_id=current_user.tenant_id,
        incident_id=incident_id,
        failed_service=failed_service,
    )

    if report is None:
        raise HTTPException(
            status_code=404,
            detail="Incident or recovery service was not found.",
        )

    pdf_buffer = build_recovery_plan_pdf(report)

    audit_entry = AuditLog(
        user_id=current_user.id,
        tenant_id=current_user.tenant_id,
        action="recovery_report_generated",
        resource_type="recovery_report",
        resource_id=str(incident_id),
        details=_recovery_audit_details(report),
    )

    db.add(audit_entry)

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    filename = f'{report["report_id"]}.pdf'

    return StreamingResponse(
        pdf_buffer,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        },
    )
