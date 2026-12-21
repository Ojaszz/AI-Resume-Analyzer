"""AI Resume Analyzer & Job Matcher — premium Streamlit dashboard.

Local-first, no paid APIs. Upload a PDF resume, paste or choose a job
description, and explore an estimated compatibility score, skill gaps,
recommendations and a downloadable PDF report.
"""

from __future__ import annotations

import hashlib
import html
import io
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

# Import pandas before plotly so Plotly's lazy pandas checks never see a
# partially initialized module during Streamlit's script reruns.
import pandas as pd  # noqa: F401
import plotly.graph_objects as go
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from modules.job_analyzer import analyze_job_description  # noqa: E402
from modules.matching_engine import analyze_match  # noqa: E402
from modules.recommendations import build_recommendations  # noqa: E402
from modules.report_generator import build_report_bytes  # noqa: E402
from modules.resume_parser import parse_resume  # noqa: E402
from modules.skill_extractor import SKILL_CATEGORIES, get_all_skills  # noqa: E402

st.set_page_config(
    page_title="AI Resume Analyzer & Job Matcher",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

SAMPLE_DIR = BASE_DIR / "data" / "sample_job_descriptions"
SAMPLES = {
    "AI/ML Engineer Intern": SAMPLE_DIR / "ai_ml_engineer_intern.txt",
    "Python Developer Intern": SAMPLE_DIR / "python_developer_intern.txt",
    "Data Analyst Intern": SAMPLE_DIR / "data_analyst_intern.txt",
}
SAMPLE_OPTIONS = ["Paste your own description"] + list(SAMPLES.keys())

NAVIGATION = [
    "🏠 Overview",
    "📄 Upload Resume",
    "🔍 Resume Analysis",
    "🎯 Job Matching",
    "📊 Skill Gap Analysis",
    "💡 Recommendations",
    "🕘 Analysis History",
]

try:
    _ST_MAJOR_MINOR = tuple(
        int(part) for part in st.__version__.split(".")[:2] if part.isdigit()
    )
except Exception:
    _ST_MAJOR_MINOR = (1, 28)


def wide():
    """Compatibility helper: Streamlit >=1.50 uses width='stretch'."""
    return {"width": "stretch"} if _ST_MAJOR_MINOR >= (1, 50) else {"use_container_width": True}


BLUE = "#2563EB"
PURPLE = "#7C3AED"
GREEN = "#0F9D58"
AMBER = "#F59E0B"
RED = "#DC2626"
INK = "#0F172A"
MUTED = "#64748B"


# ---------------------------------------------------------------------------
# State and small helpers
# ---------------------------------------------------------------------------

def init_state() -> None:
    defaults = {
        "nav": NAVIGATION[0],
        "resume_file_name": None,
        "parsed_resume": None,
        "jd_text": "",
        "jd_label": "Custom description",
        "last_sample": "Paste your own description",
        "jd_analysis": None,
        "match_result": None,
        "recommendations": None,
        "analysis_ready": False,
        "history": [],
        "demo_loaded": False,
        "last_page_param": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def load_css() -> None:
    css_path = BASE_DIR / "assets" / "styles.css"
    if css_path.exists():
        st.markdown(
            f"<style>{css_path.read_text(encoding='utf-8')}</style>",
            unsafe_allow_html=True,
        )


def score_color(score: float) -> str:
    if score >= 75:
        return GREEN
    if score >= 50:
        return BLUE
    if score >= 30:
        return AMBER
    return RED


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""))


def chips(items, kind: str = "") -> str:
    if not items:
        return '<span class="chip chip-neutral">None detected</span>'
    css_class = f"chip {kind}".strip()
    return "".join(f'<span class="{css_class}">{esc(item)}</span>' for item in items)


def metric_card(label: str, value, sub: str = "", tone: str = "") -> str:
    return (
        f'<div class="metric-card {tone}">'
        f'<div class="metric-label">{esc(label)}</div>'
        f'<div class="metric-value">{esc(value)}</div>'
        f'<div class="metric-sub">{esc(sub)}</div>'
        "</div>"
    )


def html_list(items, ordered: bool = False) -> str:
    if not items:
        return '<p class="metric-sub">None identified.</p>'
    tag = "ol" if ordered else "ul"
    body = "".join(f"<li>{esc(item)}</li>" for item in items)
    return f'<{tag} class="reco-list">{body}</{tag}>'


def card(title: str, body: str = "", kicker: str = "") -> None:
    kicker_html = f'<div class="section-kicker">{esc(kicker)}</div>' if kicker else ""
    st.markdown(
        f'<div class="card">{kicker_html}<h3>{esc(title)}</h3>{body}</div>',
        unsafe_allow_html=True,
    )


def notice(message: str, kind: str = "info") -> None:
    st.markdown(
        f'<div class="{kind}-box">{esc(message)}</div>',
        unsafe_allow_html=True,
    )


def heading(title: str, subtitle: str = "") -> None:
    st.markdown(f"## {esc(title)}")
    if subtitle:
        st.caption(subtitle)


def load_sample_text(label: str) -> str:
    path = SAMPLES.get(label)
    if not path or not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def create_sample_resume_pdf() -> bytes:
    """Generate a realistic demo resume PDF (clearly fictional sample data)."""
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    styles = getSampleStyleSheet()
    body = styles["BodyText"]

    story = [
        Paragraph("Aarav Sharma", styles["Title"]),
        Paragraph("aarav.sharma@example.com | +91 98765 43210 | Bengaluru, India", body),
        Spacer(1, 8),
        Paragraph("PROFESSIONAL SUMMARY", styles["Heading2"]),
        Paragraph(
            "Artificial Intelligence and Data Science undergraduate with hands-on experience in Python, "
            "machine learning and data analysis. Built predictive models and dashboards during academic "
            "projects and an internship. Seeking an AI/ML engineering role.",
            body,
        ),
        Paragraph("TECHNICAL SKILLS", styles["Heading2"]),
        Paragraph(
            "Python, SQL, pandas, NumPy, scikit-learn, Machine Learning, TensorFlow, NLP, "
            "Matplotlib, Git, Docker, Jupyter, Excel, Power BI",
            body,
        ),
        Paragraph("EDUCATION", styles["Heading2"]),
        Paragraph("B.Tech in Artificial Intelligence and Data Science, VIT University, 2023–2027", body),
        Paragraph("EXPERIENCE", styles["Heading2"]),
        Paragraph(
            "Machine Learning Intern, Nova Labs — Developed a churn prediction model using scikit-learn "
            "and improved recall by 12 percent on a 10k record dataset.",
            body,
        ),
        Paragraph("PROJECTS", styles["Heading2"]),
        Paragraph(
            "Customer Churn Predictor — Built and evaluated a scikit-learn pipeline achieving 86 percent "
            "accuracy on 10,000 customer records.",
            body,
        ),
        Paragraph(
            "Library Recommendation System — Implemented an NLP based book recommender using TF-IDF "
            "and cosine similarity over 5,000 titles.",
            body,
        ),
        Paragraph("CERTIFICATIONS", styles["Heading2"]),
        Paragraph("Machine Learning Specialization, Coursera (2025)", body),
    ]
    doc.build(story)
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# Analysis pipeline
# ---------------------------------------------------------------------------

def run_analysis(record_history: bool = False) -> bool:
    """Compute and cache all analysis results when resume + JD are available."""
    resume = st.session_state.get("parsed_resume")
    jd_text = st.session_state.get("jd_text", "") or ""
    if not resume or resume.get("error") or not jd_text.strip():
        return False

    was_ready = st.session_state.get("analysis_ready", False)

    try:
        jd_analysis = analyze_job_description(jd_text)
        match_result = analyze_match(
            resume.get("raw_text", ""),
            resume.get("skills", []),
            jd_text,
            jd_analysis,
        )
        recommendations = build_recommendations(
            resume,
            match_result,
            jd_analysis,
            jd_analysis.get("required_skills", []),
            jd_analysis.get("preferred_skills", []),
        )
    except Exception as exc:  # keep the UI alive if something unexpected happens
        st.session_state.analysis_ready = False
        notice(f"Analysis could not be completed: {exc}", "error")
        return False

    st.session_state.jd_analysis = jd_analysis
    st.session_state.match_result = match_result
    st.session_state.recommendations = recommendations
    st.session_state.analysis_ready = True

    signature = hashlib.md5(
        f"{st.session_state.get('resume_file_name')}::{jd_text}".encode("utf-8")
    ).hexdigest()
    if (record_history or not was_ready) and not any(
        item["signature"] == signature for item in st.session_state.history
    ):
        st.session_state.history.insert(0, {
            "signature": signature,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "resume_name": st.session_state.get("resume_file_name") or "Resume",
            "jd_label": st.session_state.get("jd_label") or "Custom description",
            "parsed_resume": resume,
            "jd_analysis": jd_analysis,
            "match_result": match_result,
            "recommendations": recommendations,
        })
        st.session_state.history = st.session_state.history[:20]
    return True


def set_resume(data: bytes, name: str) -> None:
    """Parse uploaded/sample resume bytes and update session state."""
    try:
        parsed = parse_resume(io.BytesIO(data))
    except Exception as exc:
        parsed = {
            "raw_text": "", "error": f"Unexpected parsing error: {exc}",
            "name": None, "email": None, "phone": None, "summary": "",
            "education": [], "skills": [], "skills_by_category": {},
            "experience": [], "projects": [], "certifications": [], "word_count": 0,
        }
    st.session_state.parsed_resume = parsed
    st.session_state.resume_file_name = name
    st.session_state.analysis_ready = False
    run_analysis(record_history=True)


def download_report(match_result: Dict, resume: Dict, recs: Dict, jd: Dict,
                    file_name: str = "resume_analysis_report.pdf") -> None:
    try:
        pdf_bytes = build_report_bytes(
            resume, match_result, recs, jd,
            analysis_date=datetime.now().strftime("%Y-%m-%d %H:%M"),
        )
        st.download_button(
            "⬇️ Download PDF Report",
            data=pdf_bytes,
            file_name=file_name,
            mime="application/pdf",
            **wide(),
        )
    except Exception as exc:
        notice(f"Report could not be generated: {exc}", "error")


# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------

def gauge_figure(score: float, title: str = "") -> go.Figure:
    color = score_color(score)
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=float(score),
        number={"suffix": "%", "font": {"size": 32, "color": INK}},
        title={"text": title, "font": {"size": 12, "color": MUTED}},
        gauge={
            "axis": {"range": [0, 100], "tickwidth": 1, "tickcolor": "#CBD5E1"},
            "bar": {"color": color, "thickness": 0.7},
            "bgcolor": "white",
            "borderwidth": 1,
            "bordercolor": "#E2E8F0",
            "steps": [
                {"range": [0, 40], "color": "#FEF2F2"},
                {"range": [40, 70], "color": "#FFFBEB"},
                {"range": [70, 100], "color": "#ECFDF5"},
            ],
        },
    ))
    fig.update_layout(
        height=230,
        margin=dict(t=35, b=10, l=25, r=25),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def component_bar_figure(match: Dict) -> go.Figure:
    labels = ["TF-IDF similarity", "Keyword match", "Required skills", "Preferred skills"]
    values = [
        match.get("cosine_similarity_score", 0),
        match.get("keyword_match_score", 0),
        match.get("skill_match_score", 0),
        match.get("preferred_skill_score", 0),
    ]
    colors = [BLUE, PURPLE, GREEN, AMBER]
    fig = go.Figure(go.Bar(
        x=values, y=labels, orientation="h",
        marker_color=colors,
        text=[f"{value:.0f}%" for value in values],
        textposition="outside",
        cliponaxis=False,
    ))
    fig.update_layout(
        height=250,
        margin=dict(t=10, b=10, l=10, r=45),
        xaxis=dict(range=[0, 105], gridcolor="#E2E8F0", zeroline=False),
        yaxis=dict(autorange="reversed"),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def donut_figure(matched: int, missing: int) -> go.Figure:
    fig = go.Figure(go.Pie(
        labels=["Matched", "Missing"],
        values=[max(matched, 0), max(missing, 0)],
        hole=0.68,
        marker_colors=[GREEN, "#E2E8F0"],
        textinfo="label+value",
        textfont={"size": 11},
    ))
    fig.update_layout(
        height=240,
        margin=dict(t=10, b=10, l=10, r=10),
        paper_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
    )
    return fig


def category_coverage_figure(required, resume_skills) -> go.Figure:
    resume_set = {str(s).lower() for s in resume_skills}
    categories, matched_counts, missing_counts = [], [], []
    for category, skills in SKILL_CATEGORIES.items():
        relevant = [s for s in required if s in skills]
        if not relevant:
            continue
        matched = sum(1 for s in relevant if s.lower() in resume_set)
        categories.append(category)
        matched_counts.append(matched)
        missing_counts.append(len(relevant) - matched)

    if not categories:
        fig = go.Figure()
        fig.add_annotation(text="No required skills detected in this job description.",
                           showarrow=False, x=0.5, y=0.5, xref="paper", yref="paper")
    else:
        fig = go.Figure(data=[
            go.Bar(name="Matched", y=categories, x=matched_counts,
                   orientation="h", marker_color=GREEN),
            go.Bar(name="Missing", y=categories, x=missing_counts,
                   orientation="h", marker_color="#CBD5E1"),
        ])
    fig.update_layout(
        barmode="stack",
        height=300,
        margin=dict(t=10, b=10, l=10, r=10),
        xaxis=dict(title="Skills", gridcolor="#E2E8F0", zeroline=False),
        yaxis=dict(autorange="reversed"),
        legend=dict(orientation="h", y=-0.18),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def role_bar_figure(role_recs) -> go.Figure:
    roles = [item[0] for item in role_recs][::-1]
    scores = [item[2] for item in role_recs][::-1]
    fig = go.Figure(go.Bar(
        x=scores, y=roles, orientation="h",
        marker_color=[score_color(score) for score in scores],
        text=[f"{score:.0f}%" for score in scores],
        textposition="outside",
        cliponaxis=False,
    ))
    fig.update_layout(
        height=330,
        margin=dict(t=10, b=10, l=10, r=45),
        xaxis=dict(range=[0, 105], gridcolor="#E2E8F0", zeroline=False),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def show_chart(fig: go.Figure) -> None:
    st.plotly_chart(fig, **wide(), config={"displayModeBar": False})


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

def page_overview() -> None:
    st.markdown(
        '<div class="hero">'
        '<div class="hero-badge">LOCAL-FIRST • NO PAID APIS</div>'
        '<div class="hero-badge">TF-IDF + COSINE SIMILARITY</div>'
        '<h1>AI Resume Analyzer &amp; Job Matcher</h1>'
        '<p>Turn a PDF resume and a job description into a clear, evidence-based '
        'compatibility report. Discover missing skills, keyword gaps and the roles '
        'that best fit your profile.</p>'
        "</div>",
        unsafe_allow_html=True,
    )

    match = st.session_state.match_result
    if not st.session_state.analysis_ready or not match:
        col1, col2 = st.columns([1.4, 1])
        with col1:
            card(
                "Start your first analysis",
                html_list([
                    "Upload a text-based PDF resume in the Upload Resume page.",
                    "Paste a job description or pick one of three sample internships.",
                    "Review the estimated score, skill gaps and recommendations.",
                    "Download a polished PDF report for your records.",
                ], ordered=True),
                kicker="Getting started",
            )
            b1, b2 = st.columns(2)
            with b1:
                if st.button("📄 Upload a resume", **wide()):
                    st.session_state.nav = "📄 Upload Resume"
                    st.rerun()
            with b2:
                if st.button("🎯 Open job matching", **wide()):
                    st.session_state.nav = "🎯 Job Matching"
                    st.rerun()
        with col2:
            st.markdown(
                metric_card("Estimated compatibility", "—", "Waiting for resume + job description", "")
                + metric_card("Matched skills", "—", "From required skills", "purple")
                + metric_card("Missing skills", "—", "Skill gaps to address", "orange")
                + metric_card("Keyword coverage", "—", "JD keyword overlap", "green"),
                unsafe_allow_html=True,
            )
        return

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(metric_card(
            "Estimated compatibility", f"{match['overall_score']:.1f}%",
            "Not an official ATS score", "",
        ), unsafe_allow_html=True)
    with c2:
        st.markdown(metric_card(
            "Matched skills", f"{match['matched_required_count']}/{match['required_skill_count']}",
            "Required skills found", "purple",
        ), unsafe_allow_html=True)
    with c3:
        st.markdown(metric_card(
            "Missing skills", len(match["missing_skills"]),
            "Gaps to address truthfully", "orange",
        ), unsafe_allow_html=True)
    with c4:
        st.markdown(metric_card(
            "Keyword coverage", f"{match['keyword_match_score']:.0f}%",
            f"{len(match['matched_keywords'])} of {len(match['matched_keywords']) + len(match['missing_keywords'])} keywords",
            "green",
        ), unsafe_allow_html=True)

    left, right = st.columns([1, 1.25])
    with left:
        card("Overall compatibility", kicker="Estimated score")
        show_chart(gauge_figure(match["overall_score"], "Estimated compatibility"))
        notice(
            "This is an estimated compatibility score generated locally. "
            "It is not an official ATS score and does not guarantee any hiring outcome.",
            "warn",
        )
    with right:
        card("Score breakdown", kicker="How it is calculated")
        show_chart(component_bar_figure(match))

    with st.expander("ℹ️ How the estimated score is calculated"):
        st.markdown(
            "- **TF-IDF cosine similarity (40%)** — lexical overlap between resume and job description text.\n"
            "- **Keyword coverage (30%)** — share of important JD keywords present in the resume.\n"
            "- **Required-skill coverage (30%)** — share of required technical skills found in the resume.\n"
            "The weighted sum is scaled to 0–100. Preferred skills are reported separately and do not "
            "inflate the headline score.",
        )


def page_upload() -> None:
    heading("Upload Resume", "Text-based PDF resumes work best. Scanned PDFs need OCR first.")
    notice(
        "Your file is parsed locally in memory. Nothing is uploaded to an external service.",
        "info",
    )

    uploaded = st.file_uploader(
        "Choose a PDF resume",
        type=["pdf"],
        help="Select a text-based PDF (not an image-only scan).",
    )

    action_col1, action_col2 = st.columns([1, 1])
    with action_col1:
        if st.button("✨ Try with a sample resume", **wide()):
            set_resume(create_sample_resume_pdf(), "sample_resume.pdf")
            st.success("Sample resume loaded. You can now run a job match.")
    with action_col2:
        if st.button("🗑️ Clear resume", **wide()):
            st.session_state.parsed_resume = None
            st.session_state.resume_file_name = None
            st.session_state.analysis_ready = False
            st.rerun()

    if uploaded is not None:
        signature = f"{uploaded.name}:{uploaded.size}"
        if st.session_state.resume_file_name != signature:
            set_resume(uploaded.getvalue(), signature)
            st.success(f"Parsed **{uploaded.name}** successfully.")

    resume = st.session_state.parsed_resume
    if not resume:
        card("No resume loaded yet", "Upload a PDF or use the sample resume button above.",
             kicker="Waiting for input")
        return

    if resume.get("error"):
        notice(resume["error"], "error")
        st.markdown(
            "**What to try next:** export your resume as a text-based PDF from Word/Google Docs, "
            "or run OCR (for example Tesseract) and upload the searchable result. "
            "Password-protected PDFs must be unlocked first.",
        )
        return

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(metric_card("Candidate", resume.get("name") or "Not detected"), unsafe_allow_html=True)
    with c2:
        st.markdown(metric_card("Email", resume.get("email") or "Not detected", tone="purple"), unsafe_allow_html=True)
    with c3:
        st.markdown(metric_card("Phone", resume.get("phone") or "Not detected", tone="green"), unsafe_allow_html=True)
    with c4:
        st.markdown(metric_card("Resume length", f"{resume.get('word_count', 0)} words", tone="orange"), unsafe_allow_html=True)

    tabs = st.tabs(["Profile", "Technical Skills", "Education", "Experience", "Projects", "Certifications"])
    with tabs[0]:
        card("Professional summary", resume.get("summary") or "No summary section detected.", kicker="Profile")
    with tabs[1]:
        for category, skills in (resume.get("skills_by_category") or {}).items():
            st.markdown(f"**{category}**<br>{chips(skills, 'chip-good')}", unsafe_allow_html=True)
    with tabs[2]:
        st.markdown(html_list(resume.get("education")), unsafe_allow_html=True)
    with tabs[3]:
        st.markdown(html_list(resume.get("experience")), unsafe_allow_html=True)
    with tabs[4]:
        st.markdown(html_list(resume.get("projects")), unsafe_allow_html=True)
    with tabs[5]:
        st.markdown(html_list(resume.get("certifications")), unsafe_allow_html=True)

    with st.expander("View raw extracted text"):
        st.text_area("Raw text", resume.get("raw_text", ""), height=260, label_visibility="collapsed")


def page_resume_analysis() -> None:
    heading("Resume Analysis", "A structured view of what was extracted from your PDF.")
    resume = st.session_state.parsed_resume
    if not resume or resume.get("error"):
        notice("Upload a valid PDF resume first.", "info")
        if st.button("Go to Upload Resume"):
            st.session_state.nav = "📄 Upload Resume"
            st.rerun()
        return

    sections = {
        "Summary": bool(resume.get("summary")),
        "Education": bool(resume.get("education")),
        "Skills": bool(resume.get("skills")),
        "Experience": bool(resume.get("experience")),
        "Projects": bool(resume.get("projects")),
        "Certifications": bool(resume.get("certifications")),
    }
    detected = sum(sections.values())

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(metric_card("Sections detected", f"{detected}/{len(sections)}", tone="green"), unsafe_allow_html=True)
    with c2:
        st.markdown(metric_card("Skills found", len(resume.get("skills", [])), tone="purple"), unsafe_allow_html=True)
    with c3:
        st.markdown(metric_card("Words parsed", resume.get("word_count", 0), tone=""), unsafe_allow_html=True)

    left, right = st.columns([1, 1.3])
    with left:
        card("Section completeness", kicker="Extraction quality")
        fig = go.Figure(go.Bar(
            x=[100 if value else 0 for value in sections.values()],
            y=list(sections.keys()),
            orientation="h",
            marker_color=[GREEN if value else "#E2E8F0" for value in sections.values()],
        ))
        fig.update_layout(
            height=270, margin=dict(t=5, b=5, l=5, r=25),
            xaxis=dict(range=[0, 105], showticklabels=False, zeroline=False),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        )
        show_chart(fig)
    with right:
        card("Skills by category", kicker="Detected technologies")
        if resume.get("skills_by_category"):
            for category, skills in resume["skills_by_category"].items():
                st.markdown(f"**{category}**<br>{chips(skills)}", unsafe_allow_html=True)
        else:
            notice("No known technical skills were detected. Consider listing them explicitly.", "warn")

    with st.expander("Extracted details (table)"):
        rows = [
            {"Field": "Name", "Value": resume.get("name") or "Not detected"},
            {"Field": "Email", "Value": resume.get("email") or "Not detected"},
            {"Field": "Phone", "Value": resume.get("phone") or "Not detected"},
            {"Field": "Summary", "Value": resume.get("summary") or "Not detected"},
            {"Field": "Education", "Value": "; ".join(resume.get("education", [])) or "Not detected"},
            {"Field": "Experience", "Value": "; ".join(resume.get("experience", [])) or "Not detected"},
            {"Field": "Projects", "Value": "; ".join(resume.get("projects", [])) or "Not detected"},
            {"Field": "Certifications", "Value": "; ".join(resume.get("certifications", [])) or "Not detected"},
        ]
        st.dataframe(rows, **wide(), hide_index=True)


def page_job_matching() -> None:
    heading("Job Matching", "Compare your resume against a real job description.")
    left, right = st.columns([1.15, 1])

    with left:
        card("Job description", "Paste the text below or load a realistic sample.", kicker="Input")
        selected = st.selectbox("Load a sample description", SAMPLE_OPTIONS, key="sample_select")
        if selected != st.session_state.last_sample:
            st.session_state.last_sample = selected
            st.session_state.jd_label = selected
            if selected != SAMPLE_OPTIONS[0]:
                st.session_state.jd_text = load_sample_text(selected)
                run_analysis(record_history=True)
                st.rerun()
        previous = st.session_state.jd_text
        entered = st.text_area(
            "Paste the job description here",
            value=st.session_state.jd_text,
            height=340,
            label_visibility="collapsed",
        )
        if entered != previous:
            st.session_state.jd_text = entered
            run_analysis()
        if st.button("🔄 Refresh analysis", **wide()):
            run_analysis(record_history=True)
            st.rerun()

    with right:
        jd = st.session_state.jd_analysis
        card("Understanding the role", "Skills and requirements extracted from the description.",
             kicker="Job description analysis")
        if not jd or not st.session_state.jd_text.strip():
            notice("Add a job description to see extracted requirements.", "info")
        else:
            st.markdown("**Required skills**<br>" + chips(jd["required_skills"], "chip-good"),
                        unsafe_allow_html=True)
            st.markdown("**Preferred skills**<br>" + chips(jd["preferred_skills"]),
                        unsafe_allow_html=True)
            st.markdown("**Important keywords**<br>" + chips(jd["keywords"][:25], "chip-neutral"),
                        unsafe_allow_html=True)
            st.markdown("**Education**" + html_list(jd["education_requirements"]), unsafe_allow_html=True)
            st.markdown("**Experience**" + html_list(jd["experience_requirements"]), unsafe_allow_html=True)

    st.markdown("---")
    match = st.session_state.match_result
    if not st.session_state.analysis_ready or not match:
        notice(
            "Upload a valid resume and add a job description to generate your estimated compatibility score.",
            "info",
        )
        return

    notice(
        "Estimated compatibility score — locally computed guidance, not an official ATS score.",
        "warn",
    )
    c1, c2, c3, c4 = st.columns([1.1, 1, 1, 1])
    with c1:
        show_chart(gauge_figure(match["overall_score"], "Overall estimated score"))
    with c2:
        st.markdown(metric_card(
            "Keyword match", f"{match['keyword_match_score']:.1f}%",
            f"{len(match['matched_keywords'])} matched keywords", "purple",
        ), unsafe_allow_html=True)
        st.markdown(metric_card(
            "Skill match", f"{match['skill_match_score']:.1f}%",
            f"{match['matched_required_count']}/{match['required_skill_count']} required skills", "green",
        ), unsafe_allow_html=True)
    with c3:
        st.markdown(metric_card(
            "TF-IDF similarity", f"{match['cosine_similarity_score']:.1f}%",
            "Text-level overlap", "",
        ), unsafe_allow_html=True)
        st.markdown(metric_card(
            "Preferred skills", f"{match['preferred_skill_score']:.1f}%",
            f"{len(match['matched_preferred_skills'])} matched", "orange",
        ), unsafe_allow_html=True)
    with c4:
        card("Missing keywords", kicker="Add only if truthful")
        st.markdown(chips(match["missing_keywords"][:20], "chip-bad"), unsafe_allow_html=True)

    with st.expander("ℹ️ Score formula and interpretation"):
        st.markdown(
            "Final score = 0.40 × TF-IDF cosine similarity + 0.30 × keyword coverage + "
            "0.30 × required-skill coverage.\n\n"
            "A higher score means stronger textual and skill overlap with this specific description. "
            "It does not measure candidate quality, seniority or guaranteed interview chances.",
        )

    download_report(
        match,
        st.session_state.parsed_resume,
        st.session_state.recommendations,
        st.session_state.jd_analysis,
        file_name="resume_compatibility_report.pdf",
    )


def page_skill_gap() -> None:
    heading("Skill Gap Analysis", "What you already have versus what this role asks for.")
    match = st.session_state.match_result
    if not st.session_state.analysis_ready or not match:
        notice("Run a job match first to see your skill gap analysis.", "info")
        return

    c1, c2, c3, c4 = st.columns([1.1, 1, 1, 1])
    with c1:
        show_chart(gauge_figure(match["skill_coverage_percent"], "Required skill coverage"))
    with c2:
        st.markdown(metric_card(
            "Matched", len(match["matched_skills"]), "Required skills present", "green",
        ), unsafe_allow_html=True)
    with c3:
        st.markdown(metric_card(
            "Missing", len(match["missing_skills"]), "Required skills absent", "orange",
        ), unsafe_allow_html=True)
    with c4:
        st.markdown(metric_card(
            "Additional", len(match["additional_skills"]), "Extra skills you have", "purple",
        ), unsafe_allow_html=True)

    col1, col2 = st.columns([1.2, 1])
    with col1:
        card("Coverage by skill category", kicker="Interactive breakdown")
        show_chart(category_coverage_figure(
            match["matched_skills"] + match["missing_skills"] + match["matched_preferred_skills"],
            st.session_state.parsed_resume.get("skills", []),
        ))
    with col2:
        card("Matched vs missing", kicker="Required skills")
        show_chart(donut_figure(len(match["matched_skills"]), len(match["missing_skills"])))

    m1, m2, m3 = st.columns(3)
    with m1:
        card("Matched skills", kicker="Evidence you already have")
        st.markdown(chips(match["matched_skills"], "chip-good"), unsafe_allow_html=True)
    with m2:
        card("Missing skills", kicker="Learn or demonstrate if genuine")
        st.markdown(chips(match["missing_skills"], "chip-bad"), unsafe_allow_html=True)
    with m3:
        card("Additional skills", kicker="Beyond this job description")
        st.markdown(chips(match["additional_skills"], "chip-neutral"), unsafe_allow_html=True)

    required = match["matched_skills"] + match["missing_skills"]
    resume_set = {s.lower() for s in st.session_state.parsed_resume.get("skills", [])}
    table_rows = [
        {"Skill": skill, "Status": "Matched" if skill.lower() in resume_set else "Missing"}
        for skill in sorted(required, key=str.lower)
    ]
    if table_rows:
        with st.expander("Detailed required-skill table"):
            st.dataframe(table_rows, **wide(), hide_index=True)


def page_recommendations() -> None:
    heading("Recommendations", "Actionable, evidence-based improvements — no invented experience.")
    recs = st.session_state.recommendations
    if not st.session_state.analysis_ready or not recs:
        notice("Run a job match first to generate recommendations.", "info")
        return

    card("Analysis summary", recs["analysis_summary"], kicker="Executive summary")

    c1, c2 = st.columns(2)
    with c1:
        card("Resume sections to strengthen", kicker="Structure")
        st.markdown(html_list(recs["weak_sections"]), unsafe_allow_html=True)
        card("Professional summary tips", kicker="Positioning")
        st.markdown(html_list(recs["summary_improvements"]), unsafe_allow_html=True)
    with c2:
        card("Project description tips", kicker="Evidence")
        st.markdown(html_list(recs["project_improvements"]), unsafe_allow_html=True)
        card("Missing keywords", kicker="Add only where truthful")
        st.markdown(html_list(recs["missing_keywords"]["items"]), unsafe_allow_html=True)

    card(
        "Skills worth learning",
        f"**Priority (required by this role)**<br>{chips(recs['skills_to_learn_priority'], 'chip-bad')}"
        f"<br>**Secondary (preferred)**<br>{chips(recs['skills_to_learn_secondary'])}",
        kicker="Learning roadmap",
    )

    st.markdown("### Suggested job roles")
    notice("Role fit is based only on skills detected in your resume — it is not a career verdict.", "info")
    role_recs = recs["job_role_recommendations"]
    left, right = st.columns([1, 1.15])
    with left:
        card("Role alignment", kicker="Top matches")
        show_chart(role_bar_figure(role_recs))
    with right:
        card("Why these roles fit", kicker="Explanations")
        for role, explanation, score, matched in role_recs:
            st.markdown(f"**{esc(role)} — {score:.0f}%**")
            st.caption(explanation)
            st.markdown(chips(matched, "chip-good"), unsafe_allow_html=True)
            st.progress(min(score / 100, 1.0))
            st.markdown("")

    download_report(
        st.session_state.match_result,
        st.session_state.parsed_resume,
        recs,
        st.session_state.jd_analysis,
        file_name="resume_recommendations_report.pdf",
    )


def page_history() -> None:
    heading("Analysis History", "Your recent analyses in this browser session.")
    history = st.session_state.history
    if not history:
        notice("No analyses yet. Complete a job match to see it here.", "info")
        return

    table = [{
        "Time": item["timestamp"],
        "Resume": item["resume_name"],
        "Job description": item["jd_label"],
        "Score": f"{item['match_result']['overall_score']:.1f}%",
        "Matched": item["match_result"]["matched_required_count"],
        "Missing": len(item["match_result"]["missing_skills"]),
    } for item in history]
    st.dataframe(table, **wide(), hide_index=True)

    labels = [
        f"{item['timestamp']} — {item['jd_label']} ({item['match_result']['overall_score']:.1f}%)"
        for item in history
    ]
    selected_index = st.selectbox("View an analysis", range(len(labels)), format_func=lambda i: labels[i])

    if st.button("🗑️ Clear history", type="secondary"):
        st.session_state.history = []
        st.rerun()

    entry = history[selected_index]
    match = entry["match_result"]
    card("Saved analysis", kicker="Details")
    c1, c2 = st.columns([1, 1.2])
    with c1:
        show_chart(gauge_figure(match["overall_score"], "Estimated compatibility"))
    with c2:
        show_chart(component_bar_figure(match))
    st.markdown("**Matched skills**<br>" + chips(match["matched_skills"], "chip-good"), unsafe_allow_html=True)
    st.markdown("**Missing skills**<br>" + chips(match["missing_skills"], "chip-bad"), unsafe_allow_html=True)

    download_report(
        match,
        entry["parsed_resume"],
        entry["recommendations"],
        entry["jd_analysis"],
        file_name=f"report_{selected_index + 1}.pdf",
    )


# ---------------------------------------------------------------------------
# App shell
# ---------------------------------------------------------------------------

PAGE_PARAMS = {
    "overview": NAVIGATION[0],
    "upload": NAVIGATION[1],
    "analysis": NAVIGATION[2],
    "match": NAVIGATION[3],
    "gaps": NAVIGATION[4],
    "recommendations": NAVIGATION[5],
    "history": NAVIGATION[6],
}


def apply_query_params() -> None:
    """Support demo deep links such as ?demo=1&page=match (handy for screenshots)."""
    try:
        params = {
            key: value[0] if isinstance(value, list) else value
            for key, value in st.query_params.items()
        }
    except AttributeError:  # older Streamlit versions
        params = {
            key: values[0] if isinstance(values, list) else values
            for key, values in st.experimental_get_query_params().items()
        }

    page_key = params.get("page")
    if page_key in PAGE_PARAMS and page_key != st.session_state.last_page_param:
        st.session_state.nav = PAGE_PARAMS[page_key]
        st.session_state.last_page_param = page_key

    if params.get("demo") == "1" and not st.session_state.demo_loaded:
        set_resume(create_sample_resume_pdf(), "sample_resume.pdf")
        st.session_state.jd_text = load_sample_text("AI/ML Engineer Intern")
        st.session_state.jd_label = "AI/ML Engineer Intern"
        st.session_state.last_sample = "AI/ML Engineer Intern"
        run_analysis(record_history=True)
        st.session_state.demo_loaded = True


def main() -> None:
    init_state()
    apply_query_params()
    load_css()
    run_analysis()

    st.sidebar.markdown(
        '<div class="sidebar-brand">🧠 AI Resume Analyzer</div>'
        '<div class="sidebar-sub">Job Matching Dashboard • v1.0</div>',
        unsafe_allow_html=True,
    )
    page = st.sidebar.radio("Navigation", NAVIGATION, key="nav", label_visibility="collapsed")
    st.sidebar.markdown("---")

    resume_ready = bool(st.session_state.parsed_resume and not st.session_state.parsed_resume.get("error"))
    jd_ready = bool(st.session_state.jd_text.strip())
    st.sidebar.markdown(
        '<div class="status-pill">Resume ✓</div>' if resume_ready
        else '<div class="status-pill off">Resume ○</div>',
        unsafe_allow_html=True,
    )
    st.sidebar.markdown(
        '<div class="status-pill">Job description ✓</div>' if jd_ready
        else '<div class="status-pill off">Job description ○</div>',
        unsafe_allow_html=True,
    )
    if st.session_state.analysis_ready:
        st.sidebar.markdown(
            f'<div class="status-pill">Score {st.session_state.match_result["overall_score"]:.1f}%</div>',
            unsafe_allow_html=True,
        )
    st.sidebar.markdown("---")
    st.sidebar.caption("Runs locally • No paid APIs • Estimated scores only")
    if st.sidebar.button("Reset session", **wide()):
        for key in list(st.session_state.keys()):
            if key not in ("nav",):
                del st.session_state[key]
        init_state()
        st.rerun()

    pages = {
        NAVIGATION[0]: page_overview,
        NAVIGATION[1]: page_upload,
        NAVIGATION[2]: page_resume_analysis,
        NAVIGATION[3]: page_job_matching,
        NAVIGATION[4]: page_skill_gap,
        NAVIGATION[5]: page_recommendations,
        NAVIGATION[6]: page_history,
    }
    pages.get(page, page_overview)()


if __name__ == "__main__":
    main()
