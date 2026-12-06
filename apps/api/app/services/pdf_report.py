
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

    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=report["report_title"],
        author="RecoverAI Engineering & Consulting Initiative",
    )

    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="ReportTitle",
            parent=styles["Title"],
            fontName="Helvetica-Bold",
            fontSize=21,
            leading=26,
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
            fontSize=13,
            leading=17,
            textColor=colors.HexColor("#24527A"),
            spaceBefore=15,
            spaceAfter=8,
        )
    )

    styles.add(
        ParagraphStyle(
            name="BodySmall",
            parent=styles["BodyText"],
            fontSize=9,
            leading=13,
            textColor=colors.HexColor("#344054"),
            spaceAfter=5,
        )
    )

    styles.add(
        ParagraphStyle(
            name="TableHeader",
            parent=styles["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10,
            textColor=colors.white,
        )
    )

    styles.add(
        ParagraphStyle(
            name="TableBody",
            parent=styles["BodyText"],
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#263445"),
        )
    )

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

    metadata_table = Table(
        [
            [
                Paragraph(escape(str(cell)), styles["TableBody"])
                for cell in row
            ]
            for row in metadata
        ],
        colWidths=[38 * mm, 130 * mm],
    )

    metadata_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EAF0F6")),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#17365D")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D5DDE7")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )

    story.append(metadata_table)

    story.append(
        Paragraph("1. Executive Summary", styles["SectionHeading"])
    )

    story.append(
        Paragraph(
            escape(summary["summary"]),
            styles["BodySmall"],
        )
    )

    summary_rows = [
        ["Metric", "Result"],
        ["Services in tenant inventory", str(summary["service_count"])],
        ["Configured service dependencies", str(summary["dependency_count"])],
        [
            "Potential single points of failure",
            str(summary["potential_single_points_of_failure"]),
        ],
        [
            "Critical exposure services",
            str(summary["critical_exposure_services"]),
        ],
        [
            "High exposure services",
            str(summary["high_exposure_services"]),
        ],
        [
            "Highest exposure score",
            f'{summary["highest_exposure_score"]}/100',
        ],
    ]

    summary_table = Table(
        [
            [
                Paragraph(str(cell), styles["TableHeader"])
                if row_index == 0
                else Paragraph(escape(str(cell)), styles["TableBody"])
                for cell in row
            ]
            for row_index, row in enumerate(summary_rows)
        ],
        colWidths=[105 * mm, 63 * mm],
        repeatRows=1,
    )

    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17365D")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
                    colors.white,
                    colors.HexColor("#F2F5F9"),
                ]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D5DDE7")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )

    story.append(summary_table)

    story.append(
        Paragraph("2. Service Exposure Assessment", styles["SectionHeading"])
    )

    service_rows = [
        ["Service", "Criticality", "Exposure", "Dependents"]
    ]

    for item in report["service_assessments"]:
        service_rows.append(
            [
                item["service"],
                f'{item["criticality_score"]}/100',
                f'{item["resilience_exposure_score"]}/100',
                str(item["direct_dependents"]),
            ]
        )

    service_table = Table(
        [
            [
                Paragraph(str(cell), styles["TableHeader"])
                if row_index == 0
                else Paragraph(escape(str(cell)), styles["TableBody"])
                for cell in row
            ]
            for row_index, row in enumerate(service_rows)
        ],
        colWidths=[65 * mm, 32 * mm, 35 * mm, 36 * mm],
        repeatRows=1,
    )

    service_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#24527A")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
                    colors.white,
                    colors.HexColor("#F2F5F9"),
                ]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D5DDE7")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )

    story.append(service_table)

    story.append(
        Paragraph("3. Key Findings", styles["SectionHeading"])
    )

    if report["findings"]:
        for finding in report["findings"]:
            finding_text = (
                f'<b>{escape(finding["severity"].upper())}</b> - '
                f'<b>{escape(finding["service"])}</b>: '
                f'{escape(finding["description"])}'
            )
            story.append(
                Paragraph(finding_text, styles["BodySmall"])
            )
    else:
        story.append(
            Paragraph(
                "No findings were generated from the tenant's configured dependency model.",
                styles["BodySmall"],
            )
        )

    story.append(
        Paragraph("4. Recommended Improvements", styles["SectionHeading"])
    )

    if report["recommendations"]:
        for index, item in enumerate(report["recommendations"], start=1):
            recommendation_text = (
                f'<b>{index}. {escape(item["service"])}</b> '
                f'[{escape(item["priority"].upper())}] - '
                f'{escape(item["recommendation"])}'
            )
            story.append(
                Paragraph(recommendation_text, styles["BodySmall"])
            )
    else:
        story.append(
            Paragraph(
                "No recommendations were generated.",
                styles["BodySmall"],
            )
        )

    story.append(
        Paragraph("5. Scope and Limitations", styles["SectionHeading"])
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
