
def assess_recovery_objective_coverage(
    sites,
    products,
    ordered_product_ids,
):
    """
    Measure whether RTO/RPO objectives are configured.

    This does not prove that recovery can meet those objectives.
    It only reports configuration completeness.
    """

    ordered_ids = set(ordered_product_ids)

    missing_product_rto = sorted(
        str(product.id)
        for product in products
        if product.rto_minutes is None
    )

    missing_product_rpo = sorted(
        str(product.id)
        for product in products
        if product.rpo_minutes is None
    )

    missing_site_rto = sorted(
        str(site.id)
        for site in sites
        if site.rto_minutes is None
    )

    missing_site_rpo = sorted(
        str(site.id)
        for site in sites
        if site.rpo_minutes is None
    )

    product_count = len(products)
    ordered_count = len(ordered_ids.intersection(
        str(product.id) for product in products
    ))

    sites_with_rto = sum(
        1 for site in sites
        if site.rto_minutes is not None
    )

    sites_with_rpo = sum(
        1 for site in sites
        if site.rpo_minutes is not None
    )

    products_with_rto = product_count - len(missing_product_rto)
    products_with_rpo = product_count - len(missing_product_rpo)

    complete = not any([
        missing_product_rto,
        missing_product_rpo,
        missing_site_rto,
        missing_site_rpo,
    ])

    return {
        "product_count": product_count,
        "ordered_product_count": ordered_count,
        "excluded_product_count": product_count - ordered_count,
        "products_with_rto": products_with_rto,
        "products_with_rpo": products_with_rpo,
        "products_missing_rto": missing_product_rto,
        "products_missing_rpo": missing_product_rpo,
        "sites_with_rto": sites_with_rto,
        "sites_with_rpo": sites_with_rpo,
        "sites_missing_rto": missing_site_rto,
        "sites_missing_rpo": missing_site_rpo,
        "objective_configuration_complete": complete,
    }
