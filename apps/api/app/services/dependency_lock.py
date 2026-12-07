
import hashlib

from sqlalchemy import text
from sqlalchemy.orm import Session


def acquire_dependency_graph_lock(
    db: Session,
    tenant_id: str,
    graph_type: str,
) -> None:
    """Serialize dependency graph writes per tenant and graph type on PostgreSQL."""
    if not tenant_id or not tenant_id.strip():
        raise ValueError("A valid tenant_id is required for dependency locking.")

    if graph_type not in {"service", "product", "data_domain"}:
        raise ValueError("Unsupported dependency graph type.")

    if db.get_bind().dialect.name != "postgresql":
        return

    lock_identity = f"recoverai:dependency:{graph_type}:{tenant_id}"
    digest = hashlib.sha256(lock_identity.encode("utf-8")).digest()
    lock_key = int.from_bytes(digest[:8], byteorder="big", signed=True)

    db.execute(
        text("SELECT pg_advisory_xact_lock(:lock_key)"),
        {"lock_key": lock_key},
    )
