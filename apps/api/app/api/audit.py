
from datetime import datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.database import get_db
from app.domain.models import AuditLog, User


router = APIRouter(
    prefix="/audit",
    tags=["Audit & Security"],
)


@router.get("/logs")
def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    action: str | None = Query(default=None, max_length=100),
    resource_type: str | None = Query(default=None, max_length=100),
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    search: str | None = Query(default=None, min_length=2, max_length=150),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    filters = [
        AuditLog.tenant_id == current_user.tenant_id,
    ]

    if action:
        filters.append(AuditLog.action == action)

    if resource_type:
        filters.append(AuditLog.resource_type == resource_type)

    if start_date:
        filters.append(AuditLog.created_at >= start_date)

    if end_date:
        filters.append(AuditLog.created_at <= end_date)

    if search:
        term = f"%{search.strip()}%"
        filters.append(
            or_(
                AuditLog.action.ilike(term),
                AuditLog.resource_type.ilike(term),
                AuditLog.resource_id.ilike(term),
            )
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

    logs = db.execute(statement).scalars().all()

    return {
        "count": len(logs),
        "total": total,
        "limit": limit,
        "offset": offset,
        "logs": [
            {
                "id": str(log.id),
                "user_id": str(log.user_id) if log.user_id else None,
                "action": log.action,
                "resource_type": log.resource_type,
                "resource_id": log.resource_id,
                "details": log.details,
                "created_at": log.created_at.isoformat(),
            }
            for log in logs
        ],
    }
