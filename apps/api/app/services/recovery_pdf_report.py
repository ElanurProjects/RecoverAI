
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


def build_recovery_plan_pdf(report: dict) -> BytesIO:
    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=12 * mm,
        leftMargin=12 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=report.get(
            "report_title",
            "RecoverAI Incident Recovery Report",
        ),
        author="RecoverAI Engineering & Consulting Initiative",
    )

    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="RecoveryTitle",
            parent=styles["Title"],
            fontName="Helvetica-Bold",
            fontSize=19,
            leading=24,
            textColor=colors.HexColor("#17365D"),
            alignment=TA_LEFT,
            spaceAfter=8,
        )
    )

    styles.add(
        ParagraphStyle(
            name="RecoverySection",
            parent=styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=16,
            textColor=colors.HexColor("#24527A"),
            spaceBefore=13,
            spaceAfter=7,
        )
    )

    styles.add(
        ParagraphStyle(
            name="RecoveryBody",
            parent=styles["BodyText"],
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#344054"),
            spaceAfter=5,
        )
    )

    styles.add(
        ParagraphStyle(
            name="RecoveryTableHeader",
            parent=styles["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=6,
            leading=7.2,
            textColor=colors.white,
        )
    )

    styles.add(
        ParagraphStyle(
            name="RecoveryTableBody",
            parent=styles["BodyText"],
            fontSize=6,
            leading=7.5,
            textColor=colors.HexColor("#263445"),
        )
    )

    styles.add(
        ParagraphStyle(
            name="RecoveryWarning",
            parent=styles["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#A12B2B"),
            backColor=colors.HexColor("#FCE8E6"),
            borderColor=colors.HexColor("#E6A09A"),
            borderWidth=0.6,
            borderPadding=7,
            spaceBefore=5,
            spaceAfter=8,
        )
    )

    def safe_text(value):
        return escape(str(value if value is not None else "-"))

    def body(value):
        return Paragraph(
            safe_text(value),
            styles["RecoveryBody"],
        )

    def warning(value):
        return Paragraph(
            safe_text(value),
            styles["RecoveryWarning"],
        )

    def make_table(rows, widths):
        converted = []

        for row_index, row in enumerate(rows):
            style = (
                styles["RecoveryTableHeader"]
                if row_index == 0
                else styles["RecoveryTableBody"]
            )

            converted.append([
                Paragraph(safe_text(value), style)
                for value in row
            ])

        table = Table(
            converted,
            colWidths=widths,
            repeatRows=1,
            hAlign="LEFT",
        )

        table.setStyle(
            TableStyle([
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, 0),
                    colors.HexColor("#17365D"),
                ),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [
                        colors.white,
                        colors.HexColor("#F2F5F9"),
                    ],
                ),
                (
                    "GRID",
                    (0, 0),
                    (-1, -1),
                    0.4,
                    colors.HexColor("#D5DDE7"),
                ),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ])
        )

        return table

    def region_label(item):
        region = item.get("region")

        if isinstance(region, dict) and region:
            name = region.get("name") or "Unnamed"
            code = region.get("code")
            return f"{name} ({code})" if code else name

        name = item.get("region_name")
        code = item.get("region_code")

        if name:
            return f"{name} ({code})" if code else name

        return "Unassigned"

    def format_minutes(value):
        if value is None:
            return "-"

        return f"{value} min"

    def format_score(value):
        if value is None or isinstance(value, bool):
            return "-"

        if isinstance(value, (int, float)):
            return f"{value:.0f}/100"

        return str(value)

    def format_priority_level(value):
        if not value:
            return "Not assessed"

        return str(value).replace("_", " ").title()

    incident = report.get("incident") or {}
    risk = report.get("risk_assessment") or {}
    plan = report.get("recovery_plan") or {}
    ordering = report.get("recovery_ordering") or {}
    region_summary = report.get("region_summary") or {}
    regional_priority_summary = (
        plan.get("regional_priority_summary")
        or report.get("regional_priority_summary")
        or {}
    )
    target_summary = report.get("target_pressure_summary") or {}

    story = [
        Paragraph(
            safe_text(
                report.get(
                    "report_title",
                    "RecoverAI Incident Recovery Report",
                )
            ),
            styles["RecoveryTitle"],
        ),
        Paragraph(
            "ENGINEERING &amp; CONSULTING INITIATIVE",
            styles["RecoveryBody"],
        ),
        Spacer(1, 8),
    ]

    metadata = [
        ["Report ID", report.get("report_id", "-")],
        ["Generated at", report.get("generated_at", "-")],
        ["Incident ID", incident.get("id", "-")],
        ["Tenant", report.get("tenant_id", "-")],
        ["Report status", report.get("status", "-")],
        ["Execution mode", report.get("execution_mode", "-")],
    ]

    story.append(
        make_table(metadata, [42 * mm, 210 * mm])
    )

    # 1. Incident overview
    story.append(
        Paragraph(
            "1. Incident Overview",
            styles["RecoverySection"],
        )
    )

    incident_rows = [
        ["Field", "Value"],
        ["Title", incident.get("title", "-")],
        ["Severity", incident.get("severity", "-")],
        ["Status", incident.get("status", "-")],
        ["Description", incident.get("description") or "-"],
        ["Failed service", plan.get("failed_service", "-")],
        [
            "RTO target",
            format_minutes(incident.get("rto_minutes")),
        ],
        [
            "RPO target",
            format_minutes(incident.get("rpo_minutes")),
        ],
        [
            "Affected services",
            ", ".join(
                map(str, incident.get("affected_services") or [])
            ) or "Not specified",
        ],
    ]

    story.append(
        make_table(incident_rows, [48 * mm, 204 * mm])
    )

    # 2. Regional recovery overview
    story.append(
        Paragraph(
            "2. Regional Recovery Overview",
            styles["RecoverySection"],
        )
    )

    regions = region_summary.get("regions") or []

    story.append(
        body(
            f'Configured regions represented in recovery steps: '
            f'{region_summary.get("region_count", len(regions))}'
        )
    )

    story.append(
        body(
            f'Services without a region assignment: '
            f'{region_summary.get("unassigned_service_count", 0)}'
        )
    )

    if regions:
        region_rows = [[
            "Region",
            "Status",
            "Recovery Mode",
            "Services",
            "Priority Score",
            "Priority Level",
            "Priority Rank",
            "Highest Service Priority",
            "Target Pressure",
            "Min RTO",
            "Min RPO",
        ]]

        for region in regions:
            region_name = (
                region.get("region_name")
                or region.get("name")
                or "Unnamed"
            )

            region_code = (
                region.get("region_code")
                or region.get("code")
            )

            if region_code:
                region_name = f"{region_name} ({region_code})"

            region_rows.append([
                region_name,
                region.get("region_status")
                or region.get("status")
                or "-",
                region.get("recovery_mode")
                or region.get("region_recovery_mode")
                or "-",
                ", ".join(
                    map(str, region.get("services") or [])
                ) or "-",
                format_score(
                    region.get("region_priority_score")
                ),
                format_priority_level(
                    region.get("region_priority_level")
                ),
                region.get("region_priority_rank")
                if region.get("region_priority_rank") is not None
                else "-",
                format_score(
                    region.get("highest_priority_score")
                ),
                format_score(
                    region.get("highest_target_pressure_score")
                ),
                format_minutes(
                    region.get("minimum_rto_minutes")
                ),
                format_minutes(
                    region.get("minimum_rpo_minutes")
                ),
            ])

        story.append(
            make_table(
                region_rows,
                [
                    31 * mm,
                    18 * mm,
                    25 * mm,
                    35 * mm,
                    20 * mm,
                    23 * mm,
                    15 * mm,
                    24 * mm,
                    21 * mm,
                    18 * mm,
                    18 * mm,
                ],
            )
        )
    else:
        story.append(
            body(
                "No region assignments were found in the recovery steps."
            )
        )

    unassigned_services = region_summary.get(
        "unassigned_services",
        [],
    )

    if unassigned_services:
        story.append(
            body(
                "Services requiring region assignment review: "
                + ", ".join(map(str, unassigned_services))
            )
        )

    # 3. Regional priority analysis
    story.append(
        Paragraph(
            "3. Regional Priority Analysis",
            styles["RecoverySection"],
        )
    )

    priority_assessments = (
        regional_priority_summary.get(
            "regional_priority_assessments"
        )
        or [
            item
            for item in regions
            if item.get("region_priority_score") is not None
        ]
    )

    story.append(
        body(
            f'Regions assessed: '
            f'{regional_priority_summary.get("assessment_count", len(priority_assessments))}'
        )
    )

    story.append(
        body(
            f'Average regional priority: '
            f'{format_score(regional_priority_summary.get("average_region_priority_score"))}'
        )
    )

    highest_region = regional_priority_summary.get(
        "highest_priority_region"
    )

    if highest_region:
        highest_name = (
            highest_region.get("region_name")
            or highest_region.get("name")
            or "Unnamed"
        )

        story.append(
            body(
                f'Highest priority region: {highest_name} | '
                f'Score: {format_score(highest_region.get("region_priority_score"))} | '
                f'Level: {format_priority_level(highest_region.get("region_priority_level"))}'
            )
        )

    if priority_assessments:
        priority_rows = [[
            "Region",
            "Priority Score",
            "Level",
            "Rank",
            "Status",
            "Recovery Mode",
            "Assessment Reasons",
        ]]

        for item in priority_assessments:
            region_name = (
                item.get("region_name")
                or item.get("name")
                or "Unnamed"
            )

            reasons = item.get("region_priority_reasons") or []

            if isinstance(reasons, list):
                reason_text = "; ".join(map(str, reasons))
            else:
                reason_text = str(reasons)

            priority_rows.append([
                region_name,
                format_score(
                    item.get("region_priority_score")
                ),
                format_priority_level(
                    item.get("region_priority_level")
                ),
                item.get("region_priority_rank")
                if item.get("region_priority_rank") is not None
                else "-",
                item.get("region_status")
                or item.get("status")
                or "-",
                item.get("recovery_mode")
                or item.get("region_recovery_mode")
                or "-",
                reason_text or "No reasons supplied",
            ])

        story.append(
            make_table(
                priority_rows,
                [
                    35 * mm,
                    25 * mm,
                    23 * mm,
                    15 * mm,
                    23 * mm,
                    30 * mm,
                    97 * mm,
                ],
            )
        )
    else:
        story.append(
            body(
                "Regional priority assessments were not available "
                "in this recovery report."
            )
        )

    story.append(
        body(
            regional_priority_summary.get(
                "method",
                plan.get(
                    "regional_priority_method",
                    "Regional priority method not supplied.",
                ),
            )
        )
    )

    story.append(
        body(
            "Regional priority scores are heuristic indicators derived "
            "from configured service inventory, region status and recovery "
            "mode. They are not measured failure probabilities."
        )
    )

    # 4. RTO/RPO target pressure
    story.append(
        Paragraph(
            "4. RTO/RPO Target Pressure Analysis",
            styles["RecoverySection"],
        )
    )

    story.append(
        body(
            "Target pressure is a planning indicator derived from configured "
            "RTO and RPO urgency. It is not a prediction of actual recovery time."
        )
    )

    pressure_rows = [
        ["Metric", "Result"],
        [
            "Services assessed",
            target_summary.get("assessment_count", 0),
        ],
        [
            "Average target pressure",
            format_score(
                target_summary.get("average_target_pressure_score")
            ),
        ],
        [
            "Highest target pressure",
            format_score(
                target_summary.get("highest_target_pressure_score")
            ),
        ],
        [
            "High-pressure services",
            target_summary.get("high_pressure_service_count", 0),
        ],
        [
            "Elevated-pressure services",
            target_summary.get("elevated_pressure_service_count", 0),
        ],
        [
            "Calculation method",
            report.get(
                "target_pressure_method",
                target_summary.get("method", "-"),
            ),
        ],
    ]

    story.append(
        make_table(pressure_rows, [65 * mm, 187 * mm])
    )

    # 5. Incident risk
    story.append(
        Paragraph(
            "5. Incident Risk Assessment",
            styles["RecoverySection"],
        )
    )

    risk_rows = [["Metric", "Result"]]

    for key, value in risk.items():
        if isinstance(value, (str, int, float, bool)) or value is None:
            risk_rows.append([
                key.replace("_", " ").title(),
                value,
            ])

    if len(risk_rows) > 1:
        story.append(
            make_table(risk_rows, [75 * mm, 177 * mm])
        )
    else:
        story.append(
            body("No incident risk details are available.")
        )

    # 6. Recovery plan
    story.append(
        Paragraph(
            "6. Intelligent Recovery Plan",
            styles["RecoverySection"],
        )
    )

    story.append(
        body(
            f'Incident risk level: {plan.get("risk_level", "Not specified")} | '
            f'Incident risk score: {plan.get("risk_score", "Not specified")}/100'
        )
    )

    steps = plan.get("recovery_plan") or []

    if steps:
        step_rows = [[
            "Step",
            "Service",
            "Region",
            "Region Priority",
            "Priority Level",
            "Service Priority",
            "Target Pressure",
            "RTO",
            "RPO",
            "Action",
        ]]

        for step in steps:
            step_rows.append([
                step.get("step", "-"),
                step.get("service", "-"),
                region_label(step),
                format_score(
                    step.get("region_priority_score")
                ),
                format_priority_level(
                    step.get("region_priority_level")
                ),
                format_score(
                    step.get("priority_score")
                ),
                format_score(
                    step.get("target_pressure_score")
                ),
                format_minutes(step.get("rto_minutes")),
                format_minutes(step.get("rpo_minutes")),
                step.get("action", "-"),
            ])

        story.append(
            make_table(
                step_rows,
                [
                    10 * mm,
                    26 * mm,
                    30 * mm,
                    23 * mm,
                    24 * mm,
                    23 * mm,
                    23 * mm,
                    18 * mm,
                    18 * mm,
                    57 * mm,
                ],
            )
        )

        story.append(
            Paragraph(
                "Recovery Decision Rationale",
                styles["RecoverySection"],
            )
        )

        for step in steps:
            pressure_detail = (
                f'Target pressure: '
                f'{format_score(step.get("target_pressure_score"))} '
                f'({step.get("target_pressure_level", "not assessed")})'
            )

            regional_detail = (
                f'Regional priority: '
                f'{format_score(step.get("region_priority_score"))} '
                f'({format_priority_level(step.get("region_priority_level"))})'
            )

            story.append(
                body(
                    f'{step.get("step", "-")}. '
                    f'{step.get("service", "-")} '
                    f'[{region_label(step)}]: '
                    f'{step.get("reason", "No rationale provided.")} '
                    f'{pressure_detail}. {regional_detail}.'
                )
            )

            reasons = step.get("region_priority_reasons") or []

            if isinstance(reasons, list) and reasons:
                story.append(
                    body(
                        "Regional priority rationale: "
                        + "; ".join(map(str, reasons))
                    )
                )
    else:
        story.append(
            body("No recovery steps were generated.")
        )

    # 7. Service-specific risk and target pressure
    service_risks = report.get(
        "service_risk_assessments",
        plan.get("service_risk_assessments", []),
    ) or []

    story.append(
        Paragraph(
            "7. Service Risk and Target Pressure Details",
            styles["RecoverySection"],
        )
    )

    story.append(
        body(
            "Service risk scores are heuristic estimates derived from "
            "incident risk, service criticality, RTO urgency and RPO urgency. "
            "Target pressure combines configured RTO and RPO urgency. "
            "Neither metric represents a measured failure probability "
            "or observed recovery performance."
        )
    )

    story.append(
        body(
            f"Services assessed: "
            f'{report.get("service_risk_assessment_count", len(service_risks))}'
        )
    )

    if service_risks:
        service_risk_rows = [[
            "Service",
            "Region",
            "Service Risk",
            "Risk Level",
            "Criticality",
            "RTO",
            "RPO",
            "Target Pressure",
            "Region Priority",
            "Region Level",
            "Priority Rank",
        ]]

        for item in service_risks:
            service_risk_rows.append([
                item.get("service", "-"),
                region_label(item),
                item.get("service_risk_score", "-"),
                item.get("service_risk_level", "-"),
                item.get("criticality_score", "-"),
                format_minutes(item.get("rto_minutes")),
                format_minutes(item.get("rpo_minutes")),
                format_score(
                    item.get("target_pressure_score")
                ),
                format_score(
                    item.get("region_priority_score")
                ),
                format_priority_level(
                    item.get("region_priority_level")
                ),
                item.get("region_priority_rank")
                if item.get("region_priority_rank") is not None
                else "-",
            ])

        story.append(
            make_table(
                service_risk_rows,
                [
                    28 * mm,
                    30 * mm,
                    20 * mm,
                    20 * mm,
                    20 * mm,
                    18 * mm,
                    18 * mm,
                    24 * mm,
                    24 * mm,
                    24 * mm,
                    20 * mm,
                ],
            )
        )
    else:
        story.append(
            body("No service-specific risk assessments are available.")
        )

    # 8. Dependency ordering
    story.append(
        Paragraph(
            "8. Recovery Ordering and Dependency Validation",
            styles["RecoverySection"],
        )
    )

    story.append(
        body(
            f'Ordering method: '
            f'{ordering.get("method", plan.get("ordering_method", "Not specified"))}'
        )
    )

    story.append(
        body(
            f'Ordering status: '
            f'{ordering.get("status", plan.get("status", "Not specified"))}'
        )
    )

    cycle_detected = ordering.get(
        "cycle_detected",
        plan.get("cycle_detected", False),
    )

    story.append(
        body(
            f'Cycle detected: {"Yes" if cycle_detected else "No"}'
        )
    )

    blocked_services = ordering.get(
        "blocked_services",
        plan.get("blocked_services", []),
    )

    story.append(
        body(
            "Blocked services: "
            + (
                ", ".join(map(str, blocked_services))
                if blocked_services
                else "None"
            )
        )
    )

    if cycle_detected:
        story.append(
            warning(
                "RECOVERY ORDER BLOCKED: A dependency cycle was detected. "
                "No safe recovery sequence has been generated. Resolve "
                "the dependency configuration and reassess before "
                "performing recovery operations."
            )
        )
    else:
        story.append(
            body(
                "The proposed sequence respects the configured dependency "
                "relationships. Priority scores are advisory and do not "
                "override dependency constraints."
            )
        )

    # 9. Planning methodology
    story.append(
        Paragraph(
            "9. Planning Method",
            styles["RecoverySection"],
        )
    )

    story.append(
        body(
            f'Risk method: '
            f'{report.get("risk_method") or plan.get("risk_method", "-")}'
        )
    )

    story.append(
        body(
            f'Priority method: '
            f'{report.get("priority_method") or plan.get("priority_method", "-")}'
        )
    )

    story.append(
        body(
            f'Target pressure method: '
            f'{report.get("target_pressure_method") or target_summary.get("method", "-")}'
        )
    )

    story.append(
        body(
            f'Regional priority method: '
            f'{plan.get("regional_priority_method", "-")}'
        )
    )

    story.append(
        body(
            f'Analysis basis: {plan.get("analysis_basis", "-")}'
        )
    )

    story.append(
        body(
            f'Execution mode: {plan.get("execution_mode", "-")}'
        )
    )

    # 10. Scope and limitations
    story.append(
        Paragraph(
            "10. Scope and Limitations",
            styles["RecoverySection"],
        )
    )

    limitations = report.get("scope_and_limitations") or []

    for limitation in limitations:
        story.append(body(f"- {limitation}"))

    story.append(
        body(
            "Regional priority scores are based on configured inventory "
            "and manually maintained region metadata. They do not verify "
            "regional capacity, replication health, backup integrity, "
            "or actual failover readiness."
        )
    )

    story.append(Spacer(1, 12))

    story.append(
        body("RecoverAI | Engineering & Consulting Initiative")
    )

    story.append(
        body(
            "This report documents advisory recovery recommendations. "
            "It does not confirm production readiness or execute recovery "
            "operations. All recommendations require authorized "
            "environment-specific validation."
        )
    )

    document.build(story)
    buffer.seek(0)

    return buffer
