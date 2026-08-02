"""
ExamMate AI — Professional Guess Paper PDF Generator

Uses ReportLab to generate a professionally formatted PDF document
containing the complete Guess Paper report.

Output includes:
  - Course name, date, confidence
  - High probability topics
  - Repeated questions
  - Suggested questions (Long, Short, MCQs)
  - Surprise topics
  - AI Remark
"""

import io
import os
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, HRFlowable, ListFlowable, ListItem,
)
from reportlab.platypus.flowables import HRFlowable


def generate_guess_paper_pdf(report: dict) -> bytes:
    """
    Generate a professional Guess Paper PDF from a report dict.

    Parameters
    ----------
    report : dict
        The full report from the analysis endpoint.

    Returns
    -------
    bytes
        PDF file content as bytes.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
    )

    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        "Title2", parent=styles["Title"],
        fontSize=22, spaceAfter=6, textColor=colors.HexColor("#0a0e17"),
    )
    subtitle_style = ParagraphStyle(
        "Subtitle2", parent=styles["Normal"],
        fontSize=11, spaceAfter=20, textColor=colors.HexColor("#64748b"),
        alignment=TA_CENTER,
    )
    heading1 = ParagraphStyle(
        "H1Custom", parent=styles["Heading1"],
        fontSize=16, spaceBefore=20, spaceAfter=10,
        textColor=colors.HexColor("#1e293b"),
        borderWidth=0, borderPadding=0,
    )
    heading2 = ParagraphStyle(
        "H2Custom", parent=styles["Heading2"],
        fontSize=13, spaceBefore=14, spaceAfter=8,
        textColor=colors.HexColor("#334155"),
    )
    body_style = ParagraphStyle(
        "BodyCustom", parent=styles["Normal"],
        fontSize=10, leading=14, spaceAfter=6,
        textColor=colors.HexColor("#475569"),
        alignment=TA_JUSTIFY,
    )
    small_style = ParagraphStyle(
        "SmallCustom", parent=styles["Normal"],
        fontSize=8.5, leading=11, textColor=colors.HexColor("#94a3b8"),
    )
    center_style = ParagraphStyle(
        "CenterCustom", parent=body_style,
        alignment=TA_CENTER, spaceAfter=4,
    )

    elements = []

    # ── Title Page ──────────────────────────────────────────────────
    elements.append(Spacer(1, 30 * mm))
    elements.append(Paragraph("ExamMate AI", title_style))
    elements.append(Paragraph("Smart Exam Predictor", subtitle_style))
    elements.append(HRFlowable(width="60%", thickness=1, color=colors.HexColor("#22d3ee")))
    elements.append(Spacer(1, 8 * mm))
    elements.append(Paragraph(
        f"Generated: {datetime.now().strftime('%B %d, %Y at %I:%M %p')}",
        center_style
    ))
    elements.append(Spacer(1, 4 * mm))

    # Course info
    course_info = [
        ["Course Name", report.get("detected_course", "N/A")],
        ["Prediction Confidence", f"{report.get('confidence_score', {}).get('overall', 0)}%"],
        ["Lecture Files", str(report.get("total_lectures", 0))],
        ["Past Paper Files", str(report.get("total_past_papers", 0))],
        ["Questions Extracted", str(report.get("total_questions_extracted", 0))],
    ]
    info_table = Table(course_info, colWidths=[120, 300])
    info_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f8fafc")),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#1e293b")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
    ]))
    elements.append(info_table)
    elements.append(PageBreak())

    # ── High Probability Topics ────────────────────────────────────
    elements.append(Paragraph("High Probability Topics", heading1))
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e2e8f0")))
    elements.append(Spacer(1, 4))

    topics = report.get("topic_probabilities", [])
    if topics:
        topic_data = [["Topic", "Probability", "Status"]]
        for t in topics:
            prob = t.get("probability", 0)
            status = "High" if prob > 30 else "Medium" if prob > 15 else "Low"
            topic_data.append([t.get("category", "N/A"), f"{prob}%", status])

        topic_table = Table(topic_data, colWidths=[200, 100, 100])
        topic_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ALIGN", (1, 0), (-1, -1), "CENTER"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        elements.append(topic_table)
    else:
        elements.append(Paragraph("No topic probability data available.", body_style))
    elements.append(Spacer(1, 6 * mm))

    # ── Repeated Questions ─────────────────────────────────────────
    elements.append(Paragraph("Repeated Questions", heading1))
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e2e8f0")))
    elements.append(Spacer(1, 4))

    repeated = report.get("repeated_questions", [])
    if repeated:
        for r in repeated[:8]:
            elements.append(Paragraph(
                f"<b>Question:</b> {r.get('question', 'N/A')}", body_style
            ))
            elements.append(Paragraph(
                f"<i>Similar to:</i> {r.get('similar_to', 'N/A')} &nbsp;|&nbsp; "
                f"<i>Repeat Probability:</i> {r.get('similarity', 0) * 100:.1f}% &nbsp;|&nbsp; "
                f"<i>Topic:</i> {r.get('topic', 'N/A')}",
                small_style
            ))
            elements.append(Spacer(1, 3))
    else:
        elements.append(Paragraph("No repeated questions detected.", body_style))
    elements.append(Spacer(1, 6 * mm))

    # ── Matched Important Questions ────────────────────────────────
    elements.append(Paragraph("Matched Important Questions", heading1))
    elements.append(Paragraph(
        "Generated using Lecture Notes + Past Papers similarity analysis.",
        small_style
    ))
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e2e8f0")))
    elements.append(Spacer(1, 4))

    suggested = report.get("suggested_questions", [])
    if suggested:
        for s in suggested[:8]:
            elements.append(Paragraph(
                f"<b>Question:</b> {s.get('question', 'N/A')}", body_style
            ))
            elements.append(Paragraph(
                f"<i>Topic:</i> {s.get('topic', 'N/A')} &nbsp;|&nbsp; "
                f"<i>Probability:</i> {s.get('probability', 0)}%",
                small_style
            ))
            elements.append(Spacer(1, 3))
    else:
        elements.append(Paragraph("No matched important questions available.", body_style))
    elements.append(Spacer(1, 6 * mm))

    # ── Surprise Topics ────────────────────────────────────────────
    elements.append(Paragraph("Surprise Topics", heading1))
    elements.append(Paragraph(
        "Topics that have not appeared recently but are strongly covered in lectures.",
        small_style
    ))
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e2e8f0")))
    elements.append(Spacer(1, 4))

    surprise = report.get("surprise_topics", [])
    if surprise:
        for s in surprise:
            elements.append(Paragraph(
                f"<b>{s.get('topic', 'N/A')}</b> &mdash; "
                f"Lecture Strength: {s.get('lecture_strength', 0)}% &nbsp;|&nbsp; "
                f"Past Paper Frequency: {s.get('past_paper_frequency', 0)}%",
                body_style
            ))
    else:
        elements.append(Paragraph("No surprise topics identified.", body_style))
    elements.append(Spacer(1, 6 * mm))

    # ── Suggested Long Questions ──────────────────────────────────
    elements.append(Paragraph("Suggested Long Questions", heading1))
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e2e8f0")))
    elements.append(Spacer(1, 4))

    long_qs = report.get("suggested_long_questions", [])
    if long_qs:
        for i, q in enumerate(long_qs, 1):
            elements.append(Paragraph(
                f"<b>{i}.</b> {q.get('question', 'N/A')}", body_style
            ))
            elements.append(Paragraph(
                f"Topic: {q.get('topic', 'N/A')} &nbsp;|&nbsp; Marks: {q.get('marks', 10)}",
                small_style
            ))
            elements.append(Spacer(1, 3))
    else:
        elements.append(Paragraph("No long questions generated.", body_style))
    elements.append(Spacer(1, 6 * mm))

    # ── Suggested Short Questions ──────────────────────────────────
    elements.append(Paragraph("Suggested Short Questions", heading1))
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e2e8f0")))
    elements.append(Spacer(1, 4))

    short_qs = report.get("suggested_short_questions", [])
    if short_qs:
        for i, q in enumerate(short_qs, 1):
            elements.append(Paragraph(
                f"<b>{i}.</b> {q.get('question', 'N/A')}", body_style
            ))
            elements.append(Paragraph(
                f"Topic: {q.get('topic', 'N/A')} &nbsp;|&nbsp; Marks: {q.get('marks', 3)}",
                small_style
            ))
            elements.append(Spacer(1, 3))
    else:
        elements.append(Paragraph("No short questions generated.", body_style))
    elements.append(Spacer(1, 6 * mm))

    # ── Suggested MCQs ────────────────────────────────────────────
    elements.append(Paragraph("Suggested Multiple Choice Questions", heading1))
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e2e8f0")))
    elements.append(Spacer(1, 4))

    mcqs = report.get("suggested_mcqs", [])
    if mcqs:
        for i, q in enumerate(mcqs, 1):
            elements.append(Paragraph(
                f"<b>{i}.</b> {q.get('question', 'N/A')}", body_style
            ))
            options = q.get("options", [])
            letters = ["A", "B", "C", "D"]
            for j, opt in enumerate(options):
                elements.append(Paragraph(
                    f"&nbsp;&nbsp;&nbsp;{letters[j]}) {opt}",
                    body_style
                ))
            elements.append(Paragraph(
                f"<i>Answer: {q.get('answer', 'N/A')} &nbsp;|&nbsp; Topic: {q.get('topic', 'N/A')}</i>",
                small_style
            ))
            elements.append(Spacer(1, 3))
    else:
        elements.append(Paragraph("No MCQs generated.", body_style))
    elements.append(Spacer(1, 6 * mm))

    # ── Revision Recommendations ───────────────────────────────────
    elements.append(Paragraph("Revision Recommendations", heading1))
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e2e8f0")))
    elements.append(Spacer(1, 4))

    # Recommend topics needing more focus
    due_topics = report.get("surprise_topics", [])
    if due_topics:
        elements.append(Paragraph(
            "The following topics require additional focus based on your performance:", body_style
        ))
        for d in due_topics:
            elements.append(Paragraph(
                f"&bull; <b>{d.get('topic', 'N/A')}</b> &mdash; "
                f"Lecture coverage: {d.get('lecture_strength', 0)}% &nbsp;(strongly covered, "
                f"but only {d.get('past_paper_frequency', 0)}% in past papers)",
                body_style
            ))
    else:
        elements.append(Paragraph(
            "No specific revision recommendations. Ensure you review all topics evenly.", body_style
        ))
    elements.append(Spacer(1, 10 * mm))

    # ── AI Remark ──────────────────────────────────────────────────
    elements.append(Paragraph("AI Remark", heading1))
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e2e8f0")))
    elements.append(Spacer(1, 4))

    ai_remark = report.get("ai_remark", "")
    if ai_remark:
        elements.append(Paragraph(ai_remark, body_style))
    elements.append(Spacer(1, 4))
    elements.append(Paragraph(
        f"<b>Final Prediction Confidence: {report.get('confidence_score', {}).get('overall', 0)}%</b>",
        center_style
    ))

    # Build PDF
    doc.build(elements)
    buffer.seek(0)
    return buffer.getvalue()