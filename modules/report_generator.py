"""Downloadable PDF report generation using ReportLab."""

import io
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Sequence
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    ListFlowable,
    ListItem,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

_BLUE = colors.HexColor("#2563EB")
_LIGHT = colors.HexColor("#F1F5F9")
_BORDER = colors.HexColor("#CBD5E1")


def _styles() -> Dict:
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="ReportTitle", parent=styles["Title"], fontSize=20,
        textColor=_BLUE, spaceAfter=4,
    ))
    styles.add(ParagraphStyle(
        name="ReportSub", parent=styles["BodyText"], fontSize=9,
        textColor=colors.HexColor("#475569"), spaceAfter=10,
    ))
    styles.add(ParagraphStyle(
        name="ReportH2", parent=styles["Heading2"], fontSize=13,
        textColor=colors.HexColor("#1E293B"), spaceBefore=12, spaceAfter=5,
    ))
    styles.add(ParagraphStyle(
        name="ReportBody", parent=styles["BodyText"], fontSize=9.5,
        leading=13, spaceAfter=4,
    ))
    styles.add(ParagraphStyle(
        name="ReportSmall", parent=styles["BodyText"], fontSize=8,
        textColor=colors.HexColor("#64748B"), leading=11,
    ))
    return styles


def _safe(value) -> str:
    """Escape text so ReportLab's mini-XML parser never fails on user content."""
    return escape(str(value if value not in (None, "") else "—"))


def _paragraph(value, styles, style_name: str = "ReportBody") -> Paragraph:
    return Paragraph(_safe(value), styles[style_name])


def _bullets(items: Sequence[str], styles) -> List:
    if not items:
        return [_paragraph("None identified.", styles)]
    return [
        ListFlowable(
            [ListItem(_paragraph(item, styles), value="bullet")],
            bulletType="bullet",
            start="square",
            leftIndent=14,
        )
        for item in items
    ]


def _table_style(header: bool = True, first_col_bold: bool = False) -> TableStyle:
    commands = [
        ("GRID", (0, 0), (-1, -1), 0.4, _BORDER),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
    ]
    if header:
        commands += [
            ("BACKGROUND", (0, 0), (-1, 0), _LIGHT),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ]
    if first_col_bold:
        commands.append(("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"))
        commands.append(("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F8FAFC")))
    return TableStyle(commands)


def build_report(
    output_path,
    parsed_resume: Dict,
    match_result: Dict,
    recommendations: Dict,
    jd_analysis: Dict,
    analysis_date: str = None,
) -> None:
    """Write a PDF report of the analysis to ``output_path``."""
    if hasattr(output_path, "write"):
        target = output_path
    else:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        target = str(path)

    styles = _styles()
    doc = SimpleDocTemplate(
        target, pagesize=letter,
        leftMargin=0.7 * inch, rightMargin=0.7 * inch,
        topMargin=0.7 * inch, bottomMargin=0.7 * inch,
        title="AI Resume Analysis Report",
        author="AI Resume Analyzer & Job Matcher",
    )
    story = []

    story.append(Paragraph("AI Resume Analysis Report", styles["ReportTitle"]))
    story.append(Paragraph(
        "Estimated compatibility report — for guidance only, not an official ATS score.",
        styles["ReportSub"],
    ))
    story.append(_paragraph(
        f"Generated: {analysis_date or datetime.now().strftime('%Y-%m-%d %H:%M')}",
        styles, "ReportSmall",
    ))

    # Candidate information
    story.append(Paragraph("Candidate Information", styles["ReportH2"]))
    candidate_rows = [
        [_paragraph("Name", styles), _paragraph(parsed_resume.get("name"), styles)],
        [_paragraph("Email", styles), _paragraph(parsed_resume.get("email"), styles)],
        [_paragraph("Phone", styles), _paragraph(parsed_resume.get("phone"), styles)],
        [_paragraph("Resume length", styles),
         _paragraph(f"{parsed_resume.get('word_count', 0)} words", styles)],
    ]
    table = Table(candidate_rows, colWidths=[1.4 * inch, 5.2 * inch])
    table.setStyle(_table_style(header=False, first_col_bold=True))
    story.append(table)

    # Compatibility score
    story.append(Paragraph("Estimated Compatibility Score", styles["ReportH2"]))
    score_rows = [
        ["Metric", "Score"],
        ["Overall estimated compatibility", f"{match_result.get('overall_score', 0):.1f}%"],
        ["TF-IDF cosine similarity", f"{match_result.get('cosine_similarity_score', 0):.1f}%"],
        ["Keyword match", f"{match_result.get('keyword_match_score', 0):.1f}%"],
        ["Required skill match", f"{match_result.get('skill_match_score', 0):.1f}%"],
        ["Preferred skill match", f"{match_result.get('preferred_skill_score', 0):.1f}%"],
    ]
    score_table = Table([[Paragraph(_safe(c), styles["ReportBody"]) for c in row] for row in score_rows],
                        colWidths=[3.6 * inch, 3.0 * inch])
    score_table.setStyle(_table_style())
    story.append(score_table)
    story.append(Paragraph(
        "Score = 40% TF-IDF cosine similarity + 30% keyword coverage + 30% required-skill coverage. "
        "This is an estimate, not an official Applicant Tracking System result.",
        styles["ReportSmall"],
    ))

    # Skill match
    story.append(Paragraph("Skill Match", styles["ReportH2"]))
    skill_rows = [
        ["Category", "Items"],
        ["Matched required skills", ", ".join(match_result.get("matched_skills", [])) or "None"],
        ["Missing required skills", ", ".join(match_result.get("missing_skills", [])) or "None"],
        ["Matched preferred skills", ", ".join(match_result.get("matched_preferred_skills", [])) or "None"],
        ["Additional skills", ", ".join(match_result.get("additional_skills", [])) or "None"],
    ]
    skill_table = Table(
        [[_paragraph(row[0], styles), _paragraph(row[1], styles)] for row in skill_rows],
        colWidths=[2.1 * inch, 4.5 * inch],
    )
    skill_table.setStyle(_table_style(first_col_bold=True))
    story.append(skill_table)

    # Missing keywords
    story.append(Paragraph("Missing Keywords from Job Description", styles["ReportH2"]))
    story.extend(_bullets(match_result.get("missing_keywords", []), styles))

    # Weak sections
    story.append(Paragraph("Resume Sections to Strengthen", styles["ReportH2"]))
    story.extend(_bullets(recommendations.get("weak_sections", []), styles))

    # Project suggestions
    story.append(Paragraph("Project Improvement Suggestions", styles["ReportH2"]))
    story.extend(_bullets(recommendations.get("project_improvements", []), styles))

    # Summary suggestions
    story.append(Paragraph("Professional Summary Suggestions", styles["ReportH2"]))
    story.extend(_bullets(recommendations.get("summary_improvements", []), styles))

    # Skills to learn
    story.append(Paragraph("Skills Worth Learning", styles["ReportH2"]))
    priority = recommendations.get("skills_to_learn_priority", [])
    secondary = recommendations.get("skills_to_learn_secondary", [])
    if priority:
        story.append(Paragraph("Required by the job description:", styles["ReportBody"]))
        story.extend(_bullets(priority, styles))
    if secondary:
        story.append(Paragraph("Preferred by the job description:", styles["ReportBody"]))
        story.extend(_bullets(secondary, styles))
    if not priority and not secondary:
        story.append(_paragraph("No skill gaps identified against this job description.", styles))

    # Analysis summary
    story.append(Paragraph("Analysis Summary", styles["ReportH2"]))
    story.append(_paragraph(recommendations.get("analysis_summary", ""), styles))

    # Role recommendations
    story.append(Paragraph("Suggested Job Roles", styles["ReportH2"]))
    role_rows = [["Role", "Match", "Matched skills", "Why"]]
    for role, explanation, score, matched in recommendations.get("job_role_recommendations", []):
        role_rows.append([
            _paragraph(role, styles),
            _paragraph(f"{score:.1f}%", styles),
            _paragraph(", ".join(matched) or "None", styles),
            _paragraph(explanation, styles),
        ])
    if len(role_rows) > 1:
        role_table = Table(
            [[Paragraph(_safe(c), styles["ReportBody"]) if isinstance(c, str) else c for c in row]
             for row in role_rows],
            colWidths=[1.35 * inch, 0.65 * inch, 2.0 * inch, 2.6 * inch],
            repeatRows=1,
        )
        role_table.setStyle(_table_style())
        story.append(role_table)
        story.append(Paragraph(
            "Role match = percentage of that role's key skills found in your resume.",
            styles["ReportSmall"],
        ))
    else:
        story.append(_paragraph("No role recommendations available.", styles))

    doc.build(story)


def build_report_bytes(
    parsed_resume: Dict,
    match_result: Dict,
    recommendations: Dict,
    jd_analysis: Dict,
    analysis_date: str = None,
) -> bytes:
    """Build the report in memory and return its bytes (for Streamlit downloads)."""
    buffer = io.BytesIO()
    # ReportLab writes directly to file-like objects.
    build_report(
        buffer, parsed_resume, match_result, recommendations, jd_analysis,
        analysis_date=analysis_date,
    )
    return buffer.getvalue()
