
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
from app.services.recovery_pdf_report import build_recovery_plan_pdf


router = APIRouter(
    prefix="/reports",
    tags=["Assessment and Recovery Reports"],
)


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
            "service_count": report["executive_summary"]["service_count"],
            "dependency_count": report["executive_summary"]["dependency_count"],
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
        AuditLog.action == "recovery_report_generated",
        AuditLog.resource_type == "recovery_report",
    ]

    if incident_id:
        filters.append(AuditLog.resource_id == str(incident_id))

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
            {
                "audit_id": str(record.id),
                "incident_id": record.resource_id,
                "report_id": (record.details or {}).get("report_id"),
                "failed_service": (record.details or {}).get("failed_service"),
                "risk_score": (record.details or {}).get("risk_score"),
                "recovery_steps": (record.details or {}).get("recovery_steps"),
                "format": (record.details or {}).get("format"),
                "created_at": record.created_at.isoformat(),
            }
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
        AuditLog.action == "recovery_report_generated",
        AuditLog.resource_type == "recovery_report",
    )

    history_record = db.execute(statement).scalar_one_or_none()

    if history_record is None:
        raise HTTPException(
            status_code=404,
            detail="Recovery report history record not found.",
        )

    details = history_record.details or {}
    failed_service = details.get("failed_service")
    incident_id = history_record.resource_id

    if not failed_service or not incident_id:
        raise HTTPException(
            status_code=409,
            detail="The history record does not contain enough information to recreate the report.",
        )

    try:
        parsed_incident_id = UUID(incident_id)
    except (ValueError, TypeError) as exc:
        raise HTTPException(
            status_code=409,
            detail="The incident reference in this history record is invalid.",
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
            detail="The incident or recovery service is no longer available.",
        )

    pdf_buffer = build_recovery_plan_pdf(report)

    audit_entry = AuditLog(
        user_id=current_user.id,
        tenant_id=current_user.tenant_id,
        action="recovery_report_recreated",
        resource_type="recovery_report",
        resource_id=str(parsed_incident_id),
        details={
            "source_audit_id": str(history_record.id),
            "source_report_id": details.get("report_id"),
            "new_report_id": report["report_id"],
            "failed_service": failed_service,
            "format": "pdf",
        },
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


@router.get("/incidents/{incident_id}/recovery")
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
        details={
            "report_id": report["report_id"],
            "incident_id": str(incident_id),
            "failed_service": failed_service,
            "risk_score": report["risk_assessment"].get("risk_score"),
            "recovery_steps": report["recovery_plan"].get("total_steps", 0),
            "format": "pdf",
        },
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
