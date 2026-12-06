
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    JSON,
    String,
    UniqueConstraint,
    Uuid,
)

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


class User(Base):
    __tablename__ = "users"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    tenant_id = Column(String(100), index=True, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid4)

    user_id = Column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    tenant_id = Column(String(100), nullable=False, index=True)
    action = Column(String(100), nullable=False)
    resource_type = Column(String(100), nullable=False)
    resource_id = Column(String(100), nullable=True)
    details = Column(JSON, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )


class Service(Base):
    __tablename__ = "services"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id = Column(String(100), nullable=False, index=True)

    name = Column(String(150), nullable=False)
    description = Column(String(1000), nullable=True)
    environment = Column(String(50), nullable=False, default="production")
    status = Column(String(30), nullable=False, default="operational")

    criticality_score = Column(Integer, nullable=False, default=50)
    rto_minutes = Column(Integer, nullable=False, default=60)
    rpo_minutes = Column(Integer, nullable=False, default=15)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        UniqueConstraint("tenant_id", "name", name="uq_service_tenant_name"),
        UniqueConstraint("tenant_id", "id", name="uq_service_tenant_id"),
        CheckConstraint(
            "criticality_score >= 0 AND criticality_score <= 100",
            name="ck_service_criticality_range",
        ),
        CheckConstraint("rto_minutes > 0", name="ck_service_rto_positive"),
        CheckConstraint("rpo_minutes >= 0", name="ck_service_rpo_nonnegative"),
        Index("ix_services_tenant_created", "tenant_id", "created_at"),
    )


class ServiceDependency(Base):
    __tablename__ = "service_dependencies"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id = Column(String(100), nullable=False, index=True)

    # The service that another service depends on.
    dependency_service_id = Column(Uuid(as_uuid=True), nullable=False)

    # The service that requires the dependency service.
    dependent_service_id = Column(Uuid(as_uuid=True), nullable=False)

    description = Column(String(500), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "dependency_service_id"],
            ["services.tenant_id", "services.id"],
            ondelete="CASCADE",
            name="fk_dependency_service_same_tenant",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "dependent_service_id"],
            ["services.tenant_id", "services.id"],
            ondelete="CASCADE",
            name="fk_dependent_service_same_tenant",
        ),
        UniqueConstraint(
            "tenant_id",
            "dependency_service_id",
            "dependent_service_id",
            name="uq_service_dependency",
        ),
        CheckConstraint(
            "dependency_service_id <> dependent_service_id",
            name="ck_service_dependency_not_self",
        ),
        Index(
            "ix_service_dependencies_tenant",
            "tenant_id",
            "dependency_service_id",
            "dependent_service_id",
        ),
    )
