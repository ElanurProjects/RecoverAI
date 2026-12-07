
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from app.services.assessment_report import generate_resilience_report


def build_resilience_pdf(
    db,
    tenant_id: str,
) -> BytesIO:
    report = generate_resilience_report(
        db=db,
        tenant_id=tenant_id,
    )

    summary = report["executive_summary"]
    region_risk_summary = report["region_risk_summary"]

    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=14 * mm,
        leftMargin=14 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=report["report_title"],
        author="RecoverAI Engineering & Consulting Initiative",
    )

    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="ReportTitle",
            parent=styles["Title"],
            fontName="Helvetica-Bold",
            fontSize=20,
            leading=25,
            textColor=colors.HexColor("#17365D"),
            alignment=TA_LEFT,
            spaceAfter=8,
        )
    )

    styles.add(
        ParagraphStyle(
            name="SectionHeading",
            parent=styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=16,
            textColor=colors.HexColor("#24527A"),
            spaceBefore=14,
            spaceAfter=7,
        )
    )

    styles.add(
        ParagraphStyle(
            name="BodySmall",
            parent=styles["BodyText"],
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#344054"),
            spaceAfter=5,
        )
    )

    styles.add(
        ParagraphStyle(
            name="TableHeader",
            parent=styles["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=7,
            leading=9,
            textColor=colors.white,
        )
    )

    styles.add(
        ParagraphStyle(
            name="TableBody",
            parent=styles["BodyText"],
            fontSize=7,
            leading=9,
            textColor=colors.HexColor("#263445"),
        )
    )

    def make_table(rows, widths):
        converted = []

        for row_index, row in enumerate(rows):
            style = (
                styles["TableHeader"]
                if row_index == 0
                else styles["TableBody"]
            )

            converted.append([
                Paragraph(
                    escape(str(value if value is not None else "-")),
                    style,
                )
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
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ])
        )

        return table

    story = []

    story.append(
        Paragraph(
            escape(report["report_title"]),
            styles["ReportTitle"],
        )
    )

    story.append(
        Paragraph(
            "ENGINEERING &amp; CONSULTING INITIATIVE",
            styles["BodySmall"],
        )
    )

    story.append(
        Paragraph(
            "TENANT-SPECIFIC PROTOTYPE ASSESSMENT",
            styles["BodySmall"],
        )
    )

    story.append(Spacer(1, 8))

    metadata = [
        ["Report ID", report["report_id"]],
        ["Tenant reference", report["tenant_id"]],
        ["Generated at", report["generated_at"]],
        ["Assessment type", report["assessment_type"]],
        ["Status", report["status"]],
    ]

    story.append(
        make_table(metadata, [38 * mm, 130 * mm])
    )

    # 1. Executive summary
    story.append(
        Paragraph(
            "1. Executive Summary",
            styles["SectionHeading"],
        )
    )

    story.append(
        Paragraph(
            escape(summary["summary"]),
            styles["BodySmall"],
        )
    )

    highest_region = summary.get("highest_risk_region") or {}

    highest_region_label = (
        f'{highest_region.get("name", "-")} '
        f'({highest_region.get("code", "-")})'
        if highest_region
        else "No assigned regions"
    )

    summary_rows = [
        ["Metric", "Result"],
        ["Services in tenant inventory", summary["service_count"]],
        ["Configured service dependencies", summary["dependency_count"]],
        ["Configured regions", summary["region_count"]],
        ["Services assigned to regions", summary["assigned_service_count"]],
        ["Services without region assignment", summary["unassigned_service_count"]],
        [
            "Potential single points of failure",
            summary["potential_single_points_of_failure"],
        ],
        ["Critical exposure services", summary["critical_exposure_services"]],
        ["High exposure services", summary["high_exposure_services"]],
        [
            "Highest exposure score",
            f'{summary["highest_exposure_score"]}/100',
        ],
        [
            "Critical assigned services",
            summary["critical_regional_service_count"],
        ],
        [
            "High assigned services",
            summary["high_regional_service_count"],
        ],
        [
            "Highest regional risk density",
            f'{summary["highest_regional_risk_density"]}%',
        ],
        [
            "Region with highest risk density",
            highest_region_label,
        ],
    ]

    story.append(
        make_table(summary_rows, [105 * mm, 63 * mm])
    )

    # 2. Region inventory
    story.append(
        Paragraph(
            "2. Configured Region Inventory",
            styles["SectionHeading"],
        )
    )

    story.append(
        Paragraph(
            "The following region information is taken from the tenant's "
            "manually maintained RecoverAI inventory. Region status is not "
            "live infrastructure health telemetry.",
            styles["BodySmall"],
        )
    )

    regions = report.get("regions", [])

    if regions:
        region_rows = [[
            "Region",
            "Code",
            "Provider",
            "Location",
            "Status",
            "Recovery mode",
            "Services",
        ]]

        for region in regions:
            region_rows.append([
                region.get("name", "-"),
                region.get("code", "-"),
                region.get("cloud_provider") or "Not specified",
                region.get("location") or "Not specified",
                region.get("status", "-"),
                region.get("recovery_mode", "-"),
                region.get("assigned_service_count", 0),
            ])

        story.append(
            make_table(
                region_rows,
                [
                    30 * mm,
                    17 * mm,
                    25 * mm,
                    27 * mm,
                    20 * mm,
                    29 * mm,
                    20 * mm,
                ],
            )
        )
    else:
        story.append(
            Paragraph(
                "No regions are configured for this tenant.",
                styles["BodySmall"],
            )
        )

    # 3. Regional risk concentration
    story.append(
        Paragraph(
            "3. Regional Risk Concentration",
            styles["SectionHeading"],
        )
    )

    story.append(
        Paragraph(
            "Risk density is calculated as the percentage of services "
            "assigned to a region whose exposure score is 60 or higher. "
            "Average and maximum exposure scores are shown separately. "
            "These are configuration-based indicators, not measured "
            "regional failure probabilities.",
            styles["BodySmall"],
        )
    )

    regional_risk_rows = [[
        "Region",
        "Services",
        "Critical",
        "High",
        "Average",
        "Maximum",
        "Density",
        "Level",
    ]]

    for region in regions:
        regional_risk_rows.append([
            region.get("name", "-"),
            region.get("assigned_service_count", 0),
            region.get("critical_exposure_service_count", 0),
            region.get("high_exposure_service_count", 0),
            f'{region.get("average_exposure_score", 0)}/100',
            f'{region.get("highest_exposure_score", 0)}/100',
            f'{region.get("risk_density_score", 0)}%',
            region.get("risk_level", "-"),
        ])

    if len(regional_risk_rows) > 1:
        story.append(
            make_table(
                regional_risk_rows,
                [
                    30 * mm,
                    19 * mm,
                    19 * mm,
                    16 * mm,
                    22 * mm,
                    22 * mm,
                    20 * mm,
                    20 * mm,
                ],
            )
        )
    else:
        story.append(
            Paragraph(
                "No configured regions are available for regional risk analysis.",
                styles["BodySmall"],
            )
        )

    unassigned_services = region_risk_summary.get(
        "unassigned_services",
        [],
    )

    if unassigned_services:
        story.append(
            Paragraph(
                "Services Without Region Assignment",
                styles["SectionHeading"],
            )
        )

        unassigned_rows = [[
            "Service",
            "Exposure score",
            "Exposure level",
        ]]

        for item in unassigned_services:
            unassigned_rows.append([
                item.get("service", "-"),
                f'{item.get("resilience_exposure_score", 0)}/100',
                item.get("exposure_level", "-"),
            ])

        story.append(
            make_table(
                unassigned_rows,
                [75 * mm, 45 * mm, 45 * mm],
            )
        )

    # 4. Service exposure assessment
    story.append(
        Paragraph(
            "4. Service Exposure Assessment",
            styles["SectionHeading"],
        )
    )

    service_rows = [[
        "Service",
        "Region",
        "Region status",
        "Criticality",
        "Exposure",
        "Dependents",
    ]]

    for item in report["service_assessments"]:
        region = item.get("region") or {}

        service_rows.append([
            item["service"],
            (
                f'{region.get("name", "-")} ({region.get("code", "-")})'
                if region
                else "Unassigned"
            ),
            region.get("status", "N/A"),
            f'{item["criticality_score"]}/100',
            f'{item["resilience_exposure_score"]}/100',
            str(item["direct_dependents"]),
        ])

    story.append(
        make_table(
            service_rows,
            [
                36 * mm,
                38 * mm,
                25 * mm,
                23 * mm,
                23 * mm,
                23 * mm,
            ],
        )
    )

    # 5. Key findings
    story.append(
        Paragraph(
            "5. Key Findings",
            styles["SectionHeading"],
        )
    )

    if report["findings"]:
        for finding in report["findings"]:
            region = finding.get("region") or {}

            region_text = (
                f' | Region: {region.get("name")} '
                f'({region.get("code")})'
                if region
                else (
                    " | Region: Unassigned"
                    if finding.get("service")
                    else ""
                )
            )

            density_text = ""

            if finding.get("risk_density_score") is not None:
                density_text = (
                    f' | Risk density: '
                    f'{finding["risk_density_score"]}%'
                )

            finding_text = (
                f'<b>{escape(finding["severity"].upper())}</b> - '
                f'<b>{escape(finding.get("service") or finding.get("type", "Regional finding"))}</b>'
                f'{escape(region_text)}'
                f'{escape(density_text)}: '
                f'{escape(finding["description"])}'
            )

            story.append(
                Paragraph(
                    finding_text,
                    styles["BodySmall"],
                )
            )
    else:
        story.append(
            Paragraph(
                "No findings were generated from the tenant's configured dependency model.",
                styles["BodySmall"],
            )
        )

    # 6. Recommended improvements
    story.append(
        Paragraph(
            "6. Recommended Improvements",
            styles["SectionHeading"],
        )
    )

    if report["recommendations"]:
        for index, item in enumerate(
            report["recommendations"],
            start=1,
        ):
            region = item.get("region") or {}

            region_text = (
                f' | Region: {region.get("name")} '
                f'({region.get("code")})'
                if region
                else ""
            )

            recommendation_text = (
                f'<b>{index}. {escape(item["service"])}</b> '
                f'[{escape(item["priority"].upper())}]'
                f'{escape(region_text)} - '
                f'{escape(item["recommendation"])}'
            )

            story.append(
                Paragraph(
                    recommendation_text,
                    styles["BodySmall"],
                )
            )
    else:
        story.append(
            Paragraph(
                "No recommendations were generated.",
                styles["BodySmall"],
            )
        )

    # 7. Scope and limitations
    story.append(
        Paragraph(
            "7. Scope and Limitations",
            styles["SectionHeading"],
        )
    )

    for limitation in report["scope_and_limitations"]:
        story.append(
            Paragraph(
                f"- {escape(limitation)}",
                styles["BodySmall"],
            )
        )

    story.append(Spacer(1, 12))

    story.append(
        Paragraph(
            "<b>RecoverAI</b> | Engineering &amp; Consulting Initiative",
            styles["BodySmall"],
        )
    )

    story.append(
        Paragraph(
            "This document is a prototype assessment output based on "
            "tenant-configured data. It is not a production infrastructure "
            "audit or a certification. Production recommendations require "
            "authorized technical validation and environment-specific evidence.",
            styles["BodySmall"],
        )
    )

    document.build(story)
    buffer.seek(0)

    return buffer
