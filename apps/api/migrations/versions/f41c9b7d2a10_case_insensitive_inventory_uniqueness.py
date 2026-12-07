
"""Add case-insensitive tenant-scoped inventory uniqueness.

Revision ID: f41c9b7d2a10
Revises: dcdb6578a408
"""

from alembic import op
import sqlalchemy as sa


revision = "f41c9b7d2a10"
down_revision = "dcdb6578a408"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "uq_regions_tenant_lower_name",
        "regions",
        ["tenant_id", sa.text("lower(name)")],
        unique=True,
    )
    op.create_index(
        "uq_regions_tenant_lower_code",
        "regions",
        ["tenant_id", sa.text("lower(code)")],
        unique=True,
    )
    op.create_index(
        "uq_sites_tenant_lower_code",
        "sites",
        ["tenant_id", sa.text("lower(code)")],
        unique=True,
    )
    op.create_index(
        "uq_products_tenant_site_lower_key",
        "product_instances",
        ["tenant_id", "site_id", sa.text("lower(product_key)")],
        unique=True,
    )
    op.create_index(
        "uq_data_domains_tenant_site_lower_code",
        "data_domains",
        ["tenant_id", "site_id", sa.text("lower(code)")],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(
        "uq_data_domains_tenant_site_lower_code",
        table_name="data_domains",
    )
    op.drop_index(
        "uq_products_tenant_site_lower_key",
        table_name="product_instances",
    )
    op.drop_index(
        "uq_sites_tenant_lower_code",
        table_name="sites",
    )
    op.drop_index(
        "uq_regions_tenant_lower_code",
        table_name="regions",
    )
    op.drop_index(
        "uq_regions_tenant_lower_name",
        table_name="regions",
    )
