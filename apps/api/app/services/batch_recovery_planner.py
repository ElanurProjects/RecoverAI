
from collections import defaultdict
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.models import (
    DataDomain,
    DataDomainDependency,
    ProductDependency,
    ProductInstance,
    Site,
)
from app.services.dependency_graph import analyze_dependency_graph
from app.services.batch_recovery_assessment import (
    assess_recovery_objective_coverage,
)


PLANNING_METHOD = "tenant_scoped_multi_site_recovery_plan_v5"

HEALTHY_PRODUCT_STATUSES = {
    "operational",
    "active",
    "healthy",
}

OPTIONAL_DEPENDENCY_TYPES = {
    "optional",
}


def _text(value):
    return str(value) if value is not None else ""


def _optional_int(value):
    return int(value) if value is not None else None


def _optional_float(value):
    return float(value) if value is not None else None


def _normalize_site_ids(site_ids):
    normalized = []
    seen = set()

    for value in site_ids:
        try:
            site_id = UUID(str(value))
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError(
                f"Invalid site UUID: {value}"
            ) from exc

        if site_id not in seen:
            normalized.append(site_id)
            seen.add(site_id)

    if not normalized:
        raise ValueError(
            "At least one site must be selected."
        )

    if len(normalized) > 100:
        raise ValueError(
            "A maximum of 100 sites can be planned at once."
        )

    return normalized


def _dependency_priority(product):
    score = product.criticality_score

    return (
        -(float(score) if score is not None else 0.0),
        _text(product.product_key).lower(),
        _text(product.id),
    )


def _data_domain_priority(domain):
    return (
        0 if domain.backup_required else 1,
        0 if domain.replication_required else 1,
        (
            int(domain.rto_minutes)
            if domain.rto_minutes is not None
            else 10**9
        ),
        _text(domain.code).lower(),
        _text(domain.id),
    )


def build_batch_recovery_plan(
    db: Session,
    tenant_id,
    site_ids: list[str],
) -> dict:
    """
    Build a tenant-scoped recovery plan with separate dependency
    graphs for product instances and data domains.

    The two orders are separate planning layers. This function
    does not create a unified executable schedule and does not
    execute recovery, failover, restoration, or infrastructure
    modifications.
    """

    requested_uuids = _normalize_site_ids(site_ids)
    requested_ids = [str(item) for item in requested_uuids]

    sites = db.execute(
        select(Site).where(
            Site.tenant_id == tenant_id,
            Site.id.in_(requested_uuids),
        )
    ).scalars().all()

    sites_by_id = {
        _text(site.id): site
        for site in sites
    }

    missing_site_ids = [
        site_id
        for site_id in requested_ids
        if site_id not in sites_by_id
    ]

    if missing_site_ids:
        raise ValueError(
            "One or more selected sites do not exist in this tenant: "
            + ", ".join(missing_site_ids)
        )

    selected_site_uuids = [
        sites_by_id[site_id].id
        for site_id in requested_ids
    ]

    products = db.execute(
        select(ProductInstance).where(
            ProductInstance.tenant_id == tenant_id,
            ProductInstance.site_id.in_(selected_site_uuids),
        )
    ).scalars().all()

    products_by_id = {
        _text(product.id): product
        for product in products
    }

    product_ids = set(products_by_id)
    product_uuid_ids = [product.id for product in products]

    product_dependency_rows = []

    if product_uuid_ids:
        product_dependency_rows = db.execute(
            select(ProductDependency).where(
                ProductDependency.tenant_id == tenant_id,
                ProductDependency.dependent_product_id.in_(
                    product_uuid_ids
                ),
            )
        ).scalars().all()

    product_adjacency = defaultdict(set)
    dependency_ids_by_dependent = defaultdict(list)

    product_dependency_output = []
    external_product_dependencies = set()
    optional_external_product_dependencies = set()

    for dependency in product_dependency_rows:
        prerequisite_id = _text(
            dependency.dependency_product_id
        )
        dependent_id = _text(
            dependency.dependent_product_id
        )

        if dependent_id not in product_ids:
            continue

        dependency_type = _text(
            dependency.dependency_type
        ).lower()

        dependency_in_plan = prerequisite_id in product_ids

        dependency_ids_by_dependent[dependent_id].append(
            prerequisite_id
        )

        product_dependency_output.append({
            "dependency_id": prerequisite_id,
            "dependent_id": dependent_id,
            "dependency_type": dependency_type,
            "dependency_in_plan": dependency_in_plan,
        })

        if dependency_in_plan:
            if dependency_type not in OPTIONAL_DEPENDENCY_TYPES:
                product_adjacency[prerequisite_id].add(
                    dependent_id
                )
        elif dependency_type in OPTIONAL_DEPENDENCY_TYPES:
            optional_external_product_dependencies.add(
                prerequisite_id
            )
        else:
            external_product_dependencies.add(
                prerequisite_id
            )

    product_graph = analyze_dependency_graph(
        node_ids=product_ids,
        adjacency=product_adjacency,
        priority_key=lambda product_id: _dependency_priority(
            products_by_id[product_id]
        ),
    )

    ordered_product_ids = product_graph["ordered_ids"]
    cyclic_product_ids = product_graph["cyclic_ids"]
    blocked_product_ids = product_graph["blocked_ids"]

    data_domains = db.execute(
        select(DataDomain).where(
            DataDomain.tenant_id == tenant_id,
            DataDomain.site_id.in_(selected_site_uuids),
        )
    ).scalars().all()

    domains_by_id = {
        _text(domain.id): domain
        for domain in data_domains
    }

    data_domain_ids = set(domains_by_id)
    data_domain_uuid_ids = [
        domain.id
        for domain in data_domains
    ]

    domains_by_product = defaultdict(list)

    for domain in data_domains:
        if domain.product_instance_id is not None:
            domains_by_product[
                _text(domain.product_instance_id)
            ].append(_text(domain.id))

    data_domain_dependency_rows = []

    if data_domain_uuid_ids:
        data_domain_dependency_rows = db.execute(
            select(DataDomainDependency).where(
                DataDomainDependency.tenant_id == tenant_id,
                DataDomainDependency.dependent_data_domain_id.in_(
                    data_domain_uuid_ids
                ),
            )
        ).scalars().all()

    data_domain_adjacency = defaultdict(set)
    domain_dependency_ids_by_dependent = defaultdict(list)

    data_domain_dependency_output = []
    external_data_domain_dependencies = set()
    optional_external_data_domain_dependencies = set()

    for dependency in data_domain_dependency_rows:
        prerequisite_id = _text(
            dependency.dependency_data_domain_id
        )
        dependent_id = _text(
            dependency.dependent_data_domain_id
        )

        if dependent_id not in data_domain_ids:
            continue

        dependency_type = _text(
            dependency.dependency_type
        ).lower()

        dependency_in_plan = prerequisite_id in data_domain_ids

        domain_dependency_ids_by_dependent[
            dependent_id
        ].append(prerequisite_id)

        data_domain_dependency_output.append({
            "dependency_id": prerequisite_id,
            "dependent_id": dependent_id,
            "dependency_type": dependency_type,
            "dependency_in_plan": dependency_in_plan,
        })

        if dependency_in_plan:
            if dependency_type not in OPTIONAL_DEPENDENCY_TYPES:
                data_domain_adjacency[prerequisite_id].add(
                    dependent_id
                )
        elif dependency_type in OPTIONAL_DEPENDENCY_TYPES:
            optional_external_data_domain_dependencies.add(
                prerequisite_id
            )
        else:
            external_data_domain_dependencies.add(
                prerequisite_id
            )

    data_domain_graph = analyze_dependency_graph(
        node_ids=data_domain_ids,
        adjacency=data_domain_adjacency,
        priority_key=lambda domain_id: _data_domain_priority(
            domains_by_id[domain_id]
        ),
    )

    ordered_data_domain_ids = data_domain_graph["ordered_ids"]
    cyclic_data_domain_ids = data_domain_graph["cyclic_ids"]
    blocked_data_domain_ids = data_domain_graph["blocked_ids"]

    recovery_order = []

    for index, product_id in enumerate(
        ordered_product_ids,
        start=1,
    ):
        product = products_by_id[product_id]

        recovery_order.append({
            "order": index,
            "product_id": product_id,
            "site_id": _text(product.site_id),
            "product_key": _text(product.product_key),
            "product_name": _text(product.product_name),
            "status": _text(product.status),
            "criticality_score": _optional_float(
                product.criticality_score
            ),
            "rto_minutes": _optional_int(
                product.rto_minutes
            ),
            "rpo_minutes": _optional_int(
                product.rpo_minutes
            ),
            "dependency_product_ids": sorted(
                dependency_ids_by_dependent[product_id]
            ),
            "data_domain_ids": sorted(
                domains_by_product[product_id]
            ),
        })

    data_domain_recovery_order = []

    for index, domain_id in enumerate(
        ordered_data_domain_ids,
        start=1,
    ):
        domain = domains_by_id[domain_id]

        data_domain_recovery_order.append({
            "order": index,
            "data_domain_id": domain_id,
            "site_id": _text(domain.site_id),
            "product_instance_id": (
                _text(domain.product_instance_id)
                if domain.product_instance_id is not None
                else None
            ),
            "name": _text(domain.name),
            "code": _text(domain.code),
            "status": _text(domain.status),
            "backup_required": bool(domain.backup_required),
            "replication_required": bool(
                domain.replication_required
            ),
            "rto_minutes": _optional_int(domain.rto_minutes),
            "rpo_minutes": _optional_int(domain.rpo_minutes),
            "dependency_data_domain_ids": sorted(
                domain_dependency_ids_by_dependent[domain_id]
            ),
        })

    product_count_by_site = defaultdict(int)

    for product in products:
        product_count_by_site[
            _text(product.site_id)
        ] += 1

    site_summaries = []

    for site in sorted(
        sites,
        key=lambda item: (
            _text(item.name).lower(),
            _text(item.id),
        ),
    ):
        site_summaries.append({
            "site_id": _text(site.id),
            "site_name": _text(site.name),
            "site_code": _text(site.code),
            "status": _text(site.status),
            "product_count": product_count_by_site[
                _text(site.id)
            ],
            "rto_minutes": _optional_int(site.rto_minutes),
            "rpo_minutes": _optional_int(site.rpo_minutes),
        })

    objective_assessment = assess_recovery_objective_coverage(
        sites=sites,
        products=products,
        ordered_product_ids=ordered_product_ids,
    )

    warnings = []

    if cyclic_product_ids:
        warnings.append(
            "Product dependency cycles were detected. "
            "Products inside those cycles were excluded."
        )

    if blocked_product_ids:
        warnings.append(
            "Some products downstream of product dependency cycles "
            "were excluded."
        )

    if cyclic_data_domain_ids:
        warnings.append(
            "Data-domain dependency cycles were detected. "
            "Data domains inside those cycles were excluded."
        )

    if blocked_data_domain_ids:
        warnings.append(
            "Some data domains downstream of data-domain dependency "
            "cycles were excluded."
        )

    if external_product_dependencies:
        warnings.append(
            "Required external product dependencies exist outside "
            "the selected sites and need separate assessment."
        )

    if optional_external_product_dependencies:
        warnings.append(
            "Optional external product dependencies were found. "
            "They are reported but do not block mandatory ordering."
        )

    if external_data_domain_dependencies:
        warnings.append(
            "Required external data-domain dependencies exist outside "
            "the selected sites and need separate assessment."
        )

    if optional_external_data_domain_dependencies:
        warnings.append(
            "Optional external data-domain dependencies were found. "
            "They are reported but do not block mandatory ordering."
        )

    if not products:
        warnings.append(
            "The selected sites contain no product instances."
        )

    if not data_domains:
        warnings.append(
            "The selected sites contain no data domains."
        )

    if not objective_assessment[
        "objective_configuration_complete"
    ]:
        warnings.append(
            "RTO/RPO configuration is incomplete for some selected "
            "sites or products. Configuration completeness does not "
            "prove that recovery can meet the configured targets."
        )

    unhealthy_products = [
        product
        for product in products
        if _text(product.status).lower()
        not in HEALTHY_PRODUCT_STATUSES
    ]

    if unhealthy_products:
        warnings.append(
            "Some product instances are not marked operational, "
            "active, or healthy. Their operational state requires review."
        )

    if data_domain_dependency_rows:
        warnings.append(
            "Data-domain dependencies were included in a separate "
            "dependency order. This is not a unified executable schedule."
        )

    product_dependency_output.sort(
        key=lambda item: (
            item["dependent_id"],
            item["dependency_id"],
            item["dependency_type"],
        )
    )

    data_domain_dependency_output.sort(
        key=lambda item: (
            item["dependent_id"],
            item["dependency_id"],
            item["dependency_type"],
        )
    )

    return {
        "planning_method": PLANNING_METHOD,
        "tenant_id": _text(tenant_id),
        "selected_site_ids": requested_ids,
        "sites": site_summaries,
        "recovery_order": recovery_order,
        "data_domain_recovery_order": data_domain_recovery_order,
        "product_dependencies": product_dependency_output,
        "data_domain_dependencies": data_domain_dependency_output,
        "objective_assessment": objective_assessment,
        "data_domain_dependency_count": len(
            data_domain_dependency_rows
        ),
        "unresolved_external_dependency_count": len(
            external_product_dependencies
        ),
        "unresolved_external_data_domain_dependency_count": len(
            external_data_domain_dependencies
        ),
        "cyclic_product_ids": sorted(cyclic_product_ids),
        "blocked_product_ids": sorted(blocked_product_ids),
        "cyclic_data_domain_ids": sorted(
            cyclic_data_domain_ids
        ),
        "blocked_data_domain_ids": sorted(
            blocked_data_domain_ids
        ),
        "warnings": warnings,
        "requires_human_approval": True,
        "execution_performed": False,
        "infrastructure_modified": False,
    }
