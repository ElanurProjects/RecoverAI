
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.domain.models import AuditLog


def record_audit_log(
    db: Session,
    tenant_id: str,
    action: str,
    resource_type: str,
    user_id: UUID | None = None,
    resource_id: str | None = None,
    details: dict[str, Any] | None = None,
):
    """
    Store an audit event.

    Do not include passwords, access tokens, secrets,
    or other sensitive credentials in details.
    """

    log_entry = AuditLog(
        user_id=user_id,
        tenant_id=tenant_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details or {},
    )

    db.add(log_entry)
    db.commit()
    db.refresh(log_entry)

    return log_entry
