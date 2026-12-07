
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


class Region(Base):
    __tablename__ = "regions"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id = Column(String(100), nullable=False, index=True)

    name = Column(String(150), nullable=False)
    code = Column(String(50), nullable=False)
    cloud_provider = Column(String(50), nullable=True)
    location = Column(String(150), nullable=True)

    status = Column(String(30), nullable=False, default="active")
    recovery_mode = Column(
        String(30),
        nullable=False,
        default="active-passive",
    )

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
        UniqueConstraint(
            "tenant_id",
            "id",
            name="uq_region_tenant_id",
        ),
        UniqueConstraint(
            "tenant_id",
            "name",
            name="uq_region_tenant_name",
        ),
        UniqueConstraint(
            "tenant_id",
            "code",
            name="uq_region_tenant_code",
        ),
        CheckConstraint(
            "status IN ('active', 'degraded', 'unavailable', 'inactive')",
            name="ck_region_status",
        ),
        CheckConstraint(
            "recovery_mode IN ('active-active', 'active-passive', 'pilot-light', 'backup-restore')",
            name="ck_region_recovery_mode",
        ),
        Index(
            "ix_regions_tenant_status",
            "tenant_id",
            "status",
        ),
    )


class Service(Base):
    __tablename__ = "services"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id = Column(String(100), nullable=False, index=True)

    name = Column(String(150), nullable=False)
    description = Column(String(1000), nullable=True)
    environment = Column(String(50), nullable=False, default="production")
    status = Column(String(30), nullable=False, default="operational")

    region_id = Column(Uuid(as_uuid=True), nullable=True)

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
        UniqueConstraint(
            "tenant_id",
            "name",
            name="uq_service_tenant_name",
        ),
        UniqueConstraint(
            "tenant_id",
            "id",
            name="uq_service_tenant_id",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "region_id"],
            ["regions.tenant_id", "regions.id"],
            ondelete="RESTRICT",
            name="fk_service_region_same_tenant",
        ),
        CheckConstraint(
            "criticality_score >= 0 AND criticality_score <= 100",
            name="ck_service_criticality_range",
        ),
        CheckConstraint(
            "rto_minutes > 0",
            name="ck_service_rto_positive",
        ),
        CheckConstraint(
            "rpo_minutes >= 0",
            name="ck_service_rpo_nonnegative",
        ),
        Index(
            "ix_services_tenant_created",
            "tenant_id",
            "created_at",
        ),
        Index(
            "ix_services_tenant_region",
            "tenant_id",
            "region_id",
        ),
    )


class ServiceDependency(Base):
    __tablename__ = "service_dependencies"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id = Column(String(100), nullable=False, index=True)

    dependency_service_id = Column(Uuid(as_uuid=True), nullable=False)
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


class Site(Base):
    """
    A customer environment belonging to a tenant.
    A tenant can own multiple independently recoverable sites.
    """

    __tablename__ = "sites"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id = Column(String(100), nullable=False, index=True)

    name = Column(String(150), nullable=False)
    code = Column(String(80), nullable=False)
    description = Column(String(1000), nullable=True)

    environment = Column(
        String(50),
        nullable=False,
        default="production",
    )

    status = Column(
        String(30),
        nullable=False,
        default="active",
    )

    region_id = Column(Uuid(as_uuid=True), nullable=True)

    rto_minutes = Column(Integer, nullable=False, default=60)
    rpo_minutes = Column(Integer, nullable=False, default=15)

    metadata_json = Column(JSON, nullable=False, default=dict)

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
        UniqueConstraint(
            "tenant_id",
            "id",
            name="uq_site_tenant_id",
        ),
        UniqueConstraint(
            "tenant_id",
            "name",
            name="uq_site_tenant_name",
        ),
        UniqueConstraint(
            "tenant_id",
            "code",
            name="uq_site_tenant_code",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "region_id"],
            ["regions.tenant_id", "regions.id"],
            ondelete="RESTRICT",
            name="fk_site_region_same_tenant",
        ),
        CheckConstraint(
            "status IN ('active', 'degraded', 'unavailable', 'inactive', 'recovering')",
            name="ck_site_status",
        ),
        CheckConstraint(
            "rto_minutes > 0",
            name="ck_site_rto_positive",
        ),
        CheckConstraint(
            "rpo_minutes >= 0",
            name="ck_site_rpo_nonnegative",
        ),
        Index(
            "ix_sites_tenant_status",
            "tenant_id",
            "status",
        ),
        Index(
            "ix_sites_tenant_region",
            "tenant_id",
            "region_id",
        ),
    )


class ProductInstance(Base):
    """
    An independently identifiable product instance inside a customer site.
    """

    __tablename__ = "product_instances"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id = Column(String(100), nullable=False, index=True)

    site_id = Column(Uuid(as_uuid=True), nullable=False)
    service_id = Column(Uuid(as_uuid=True), nullable=True)
    region_id = Column(Uuid(as_uuid=True), nullable=True)

    product_key = Column(String(80), nullable=False)
    product_name = Column(String(150), nullable=False)
    vendor = Column(String(100), nullable=True)
    version = Column(String(80), nullable=True)

    environment = Column(
        String(50),
        nullable=False,
        default="production",
    )

    status = Column(
        String(30),
        nullable=False,
        default="operational",
    )

    criticality_score = Column(Integer, nullable=False, default=50)
    rto_minutes = Column(Integer, nullable=False, default=60)
    rpo_minutes = Column(Integer, nullable=False, default=15)

    metadata_json = Column(JSON, nullable=False, default=dict)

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
        UniqueConstraint(
            "tenant_id",
            "id",
            name="uq_product_instance_tenant_id",
        ),
        UniqueConstraint(
            "tenant_id",
            "site_id",
            "id",
            name="uq_product_instance_tenant_site_id",
        ),
        UniqueConstraint(
            "tenant_id",
            "site_id",
            "product_key",
            name="uq_product_instance_site_key",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "site_id"],
            ["sites.tenant_id", "sites.id"],
            ondelete="CASCADE",
            name="fk_product_site_same_tenant",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "service_id"],
            ["services.tenant_id", "services.id"],
            ondelete="RESTRICT",
            name="fk_product_service_same_tenant",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "region_id"],
            ["regions.tenant_id", "regions.id"],
            ondelete="RESTRICT",
            name="fk_product_region_same_tenant",
        ),
        CheckConstraint(
            "status IN ('operational', 'degraded', 'unavailable', 'inactive', 'recovering')",
            name="ck_product_instance_status",
        ),
        CheckConstraint(
            "criticality_score >= 0 AND criticality_score <= 100",
            name="ck_product_instance_criticality",
        ),
        CheckConstraint(
            "rto_minutes > 0",
            name="ck_product_instance_rto",
        ),
        CheckConstraint(
            "rpo_minutes >= 0",
            name="ck_product_instance_rpo",
        ),
        Index(
            "ix_product_instances_tenant_site",
            "tenant_id",
            "site_id",
        ),
        Index(
            "ix_product_instances_tenant_service",
            "tenant_id",
            "service_id",
        ),
        Index(
            "ix_product_instances_tenant_status",
            "tenant_id",
            "status",
        ),
    )


class DataDomain(Base):
    """
    A logical data area owned by a site and optionally associated
    with a product instance.
    """

    __tablename__ = "data_domains"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id = Column(String(100), nullable=False, index=True)

    site_id = Column(Uuid(as_uuid=True), nullable=False)
    product_instance_id = Column(Uuid(as_uuid=True), nullable=True)

    name = Column(String(150), nullable=False)
    code = Column(String(80), nullable=False)
    description = Column(String(1000), nullable=True)

    data_type = Column(String(80), nullable=True)
    classification = Column(
        String(50),
        nullable=False,
        default="internal",
    )

    status = Column(
        String(30),
        nullable=False,
        default="available",
    )

    backup_required = Column(Boolean, nullable=False, default=True)
    replication_required = Column(Boolean, nullable=False, default=False)

    rto_minutes = Column(Integer, nullable=False, default=60)
    rpo_minutes = Column(Integer, nullable=False, default=15)

    metadata_json = Column(JSON, nullable=False, default=dict)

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
        UniqueConstraint(
            "tenant_id",
            "id",
            name="uq_data_domain_tenant_id",
        ),
        UniqueConstraint(
            "tenant_id",
            "site_id",
            "code",
            name="uq_data_domain_site_code",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "site_id"],
            ["sites.tenant_id", "sites.id"],
            ondelete="CASCADE",
            name="fk_data_domain_site_same_tenant",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "site_id", "product_instance_id"],
            [
                "product_instances.tenant_id",
                "product_instances.site_id",
                "product_instances.id",
            ],
            ondelete="RESTRICT",
            name="fk_data_domain_product_same_site",
        ),
        CheckConstraint(
            "classification IN ('public', 'internal', 'confidential', 'restricted')",
            name="ck_data_domain_classification",
        ),
        CheckConstraint(
            "status IN ('available', 'degraded', 'unavailable', 'restoring', 'archived')",
            name="ck_data_domain_status",
        ),
        CheckConstraint(
            "rto_minutes > 0",
            name="ck_data_domain_rto",
        ),
        CheckConstraint(
            "rpo_minutes >= 0",
            name="ck_data_domain_rpo",
        ),
        Index(
            "ix_data_domains_tenant_site",
            "tenant_id",
            "site_id",
        ),
        Index(
            "ix_data_domains_tenant_product",
            "tenant_id",
            "product_instance_id",
        ),
        Index(
            "ix_data_domains_tenant_status",
            "tenant_id",
            "status",
        ),
    )


class ProductDependency(Base):
    """
    Directed dependency between two product instances.
    dependency_product_id is required before dependent_product_id
    can be safely restored.
    """

    __tablename__ = "product_dependencies"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id = Column(String(100), nullable=False, index=True)

    dependency_product_id = Column(Uuid(as_uuid=True), nullable=False)
    dependent_product_id = Column(Uuid(as_uuid=True), nullable=False)

    dependency_type = Column(
        String(50),
        nullable=False,
        default="required",
    )

    description = Column(String(500), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "dependency_product_id"],
            ["product_instances.tenant_id", "product_instances.id"],
            ondelete="CASCADE",
            name="fk_product_dependency_source_same_tenant",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "dependent_product_id"],
            ["product_instances.tenant_id", "product_instances.id"],
            ondelete="CASCADE",
            name="fk_product_dependency_target_same_tenant",
        ),
        UniqueConstraint(
            "tenant_id",
            "dependency_product_id",
            "dependent_product_id",
            name="uq_product_dependency",
        ),
        CheckConstraint(
            "dependency_product_id <> dependent_product_id",
            name="ck_product_dependency_not_self",
        ),
        CheckConstraint(
            "dependency_type IN ('required', 'optional', 'data', 'identity', 'integration')",
            name="ck_product_dependency_type",
        ),
        Index(
            "ix_product_dependencies_tenant",
            "tenant_id",
            "dependency_product_id",
            "dependent_product_id",
        ),
    )


class DataDomainDependency(Base):
    """
    Directed dependency between two data domains.
    """

    __tablename__ = "data_domain_dependencies"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id = Column(String(100), nullable=False, index=True)

    dependency_data_domain_id = Column(Uuid(as_uuid=True), nullable=False)
    dependent_data_domain_id = Column(Uuid(as_uuid=True), nullable=False)

    dependency_type = Column(
        String(50),
        nullable=False,
        default="required",
    )

    description = Column(String(500), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "dependency_data_domain_id"],
            ["data_domains.tenant_id", "data_domains.id"],
            ondelete="CASCADE",
            name="fk_data_dependency_source_same_tenant",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "dependent_data_domain_id"],
            ["data_domains.tenant_id", "data_domains.id"],
            ondelete="CASCADE",
            name="fk_data_dependency_target_same_tenant",
        ),
        UniqueConstraint(
            "tenant_id",
            "dependency_data_domain_id",
            "dependent_data_domain_id",
            name="uq_data_domain_dependency",
        ),
        CheckConstraint(
            "dependency_data_domain_id <> dependent_data_domain_id",
            name="ck_data_domain_dependency_not_self",
        ),
        CheckConstraint(
            "dependency_type IN ('required', 'optional', 'consistency', 'replication')",
            name="ck_data_domain_dependency_type",
        ),
        Index(
            "ix_data_domain_dependencies_tenant",
            "tenant_id",
            "dependency_data_domain_id",
            "dependent_data_domain_id",
        ),
    )
