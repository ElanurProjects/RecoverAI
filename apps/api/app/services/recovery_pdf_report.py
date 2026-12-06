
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


def build_recovery_plan_pdf(report: dict) -> BytesIO:
    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=17 * mm,
        leftMargin=17 * mm,
        topMargin=17 * mm,
        bottomMargin=17 * mm,
        title=report["report_title"],
        author="RecoverAI Engineering & Consulting Initiative",
    )

    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="RecoveryTitle",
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
            name="RecoverySection",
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
            name="RecoveryBody",
            parent=styles["BodyText"],
            fontSize=8.5,
            leading=12,
            textColor=colors.HexColor("#344054"),
            spaceAfter=5,
        )
    )

    styles.add(
        ParagraphStyle(
            name="RecoveryTableHeader",
            parent=styles["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=7.5,
            leading=9,
            textColor=colors.white,
        )
    )

    styles.add(
        ParagraphStyle(
            name="RecoveryTableBody",
            parent=styles["BodyText"],
            fontSize=7.5,
            leading=10,
            textColor=colors.HexColor("#263445"),
        )
    )

    def body(value):
        return Paragraph(
            escape(str(value if value is not None else "-")),
            styles["RecoveryBody"],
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
                    [colors.white, colors.HexColor("#F2F5F9")],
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

    incident = report["incident"]
    risk = report["risk_assessment"]
    plan = report["recovery_plan"]

    story = [
        Paragraph(
            escape(report["report_title"]),
            styles["RecoveryTitle"],
        ),
        Paragraph(
            "ENGINEERING &amp; CONSULTING INITIATIVE",
            styles["RecoveryBody"],
        ),
        Spacer(1, 8),
    ]

    metadata = [
        ["Report ID", report["report_id"]],
        ["Generated at", report["generated_at"]],
        ["Incident ID", incident["id"]],
        ["Tenant", report["tenant_id"]],
        ["Report status", report["status"]],
        ["Execution mode", report["execution_mode"]],
    ]

    story.append(
        make_table(metadata, [38 * mm, 130 * mm])
    )

    story.append(
        Paragraph("1. Incident Overview", styles["RecoverySection"])
    )

    incident_rows = [
        ["Field", "Value"],
        ["Title", incident["title"]],
        ["Severity", incident["severity"]],
        ["Status", incident["status"]],
        ["Description", incident["description"] or "-"],
        ["Failed service", plan["failed_service"]],
        ["RTO target", f'{incident["rto_minutes"]} minutes'],
        ["RPO target", f'{incident["rpo_minutes"]} minutes'],
        [
            "Affected services",
            ", ".join(map(str, incident["affected_services"]))
            if incident["affected_services"]
            else "Not specified",
        ],
    ]

    story.append(
        make_table(incident_rows, [42 * mm, 126 * mm])
    )

    story.append(
        Paragraph("2. Risk Assessment", styles["RecoverySection"])
    )

    risk_rows = [["Metric", "Result"]]

    for key, value in risk.items():
        if isinstance(value, (str, int, float, bool)) or value is None:
            risk_rows.append([key.replace("_", " ").title(), value])

    story.append(
        make_table(risk_rows, [75 * mm, 93 * mm])
    )

    story.append(
        Paragraph("3. Intelligent Recovery Plan", styles["RecoverySection"])
    )

    story.append(
        body(
            f'Risk level: {plan.get("risk_level", "Not specified")} | '
            f'Risk score: {plan.get("risk_score", "Not specified")}/100'
        )
    )

    steps = plan.get("recovery_plan", [])

    if steps:
        step_rows = [[
            "Step",
            "Service",
            "Priority",
            "Score",
            "Action",
        ]]

        for step in steps:
            step_rows.append([
                step.get("step", "-"),
                step.get("service", "-"),
                step.get("impact_level", "-"),
                step.get("priority_score", "-"),
                step.get("action", "-"),
            ])

        story.append(
            make_table(
                step_rows,
                [12 * mm, 35 * mm, 25 * mm, 20 * mm, 76 * mm],
            )
        )

        story.append(
            Paragraph(
                "Recovery Decision Rationale",
                styles["RecoverySection"],
            )
        )

        for step in steps:
            story.append(
                body(
                    f'{step.get("step", "-")}. '
                    f'{step.get("service", "-")}: '
                    f'{step.get("reason", "No rationale provided.")}'
                )
            )
    else:
        story.append(
            body("No recovery steps were generated.")
        )

    story.append(
        Paragraph("4. Planning Method", styles["RecoverySection"])
    )

    story.append(
        body(f'Priority method: {plan.get("priority_method", "-")}')
    )
    story.append(
        body(f'Analysis basis: {plan.get("analysis_basis", "-")}')
    )
    story.append(
        body(f'Execution mode: {plan.get("execution_mode", "-")}')
    )

    story.append(
        Paragraph("5. Scope and Limitations", styles["RecoverySection"])
    )

    for limitation in report["scope_and_limitations"]:
        story.append(body(f"- {limitation}"))

    story.append(Spacer(1, 12))

    story.append(
        body(
            "<b>RecoverAI</b> | Engineering &amp; Consulting Initiative"
        )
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
