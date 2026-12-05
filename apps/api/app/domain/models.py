from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import Column, DateTime, Integer, JSON, String, Uuid

from app.core.database import Base


class Incident(Base):
    __tablename__ = "incidents"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id = Column(String(100), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    description = Column(String(2000), nullable=False)
    severity = Column(String(20), nullable=False)
    status = Column(String(30), nullable=False, default="detected")
    affected_services = Column(JSON, nullable=False)
    rto_minutes = Column(Integer, nullable=False)
    rpo_minutes = Column(Integer, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
