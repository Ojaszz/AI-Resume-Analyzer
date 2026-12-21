"""Actionable, non-fabricated resume and career recommendations."""

from typing import Dict, List, Sequence, Tuple

try:  # package import (preferred)
    from .skill_extractor import canonicalize_skill
except ImportError:  # direct script / flat import
    from skill_extractor import canonicalize_skill  # type: ignore

# Roles requested by the project brief, defined using canonical skill names.
_ROLE_DEFINITIONS = [
    {
        "role": "AI/ML Engineer",
        "skills": {
            "Python", "Machine Learning", "Deep Learning", "TensorFlow",
            "Keras", "PyTorch", "scikit-learn", "pandas", "NumPy", "NLP",
            "Computer Vision",
        },
        "explanation": "Python plus ML frameworks and data-science libraries indicate a strong AI/ML fit.",
    },
    {
        "role": "Data Scientist",
        "skills": {
            "Python", "R", "SQL", "Statistics", "Probability", "pandas",
            "NumPy", "Matplotlib", "Seaborn", "Tableau", "Power BI",
            "Machine Learning", "Jupyter",
        },
        "explanation": "Statistics, data visualization and Python modelling experience fit this role.",
    },
    {
        "role": "Data Analyst",
        "skills": {
            "SQL", "Excel", "Tableau", "Power BI", "pandas", "NumPy",
            "Statistics", "Data Visualization", "PostgreSQL", "MySQL",
        },
        "explanation": "SQL, spreadsheets and BI/dashboard tooling are core analyst strengths.",
    },
    {
        "role": "Python Developer",
        "skills": {
            "Python", "Django", "Flask", "FastAPI", "REST API", "SQL",
            "Git", "GitHub",
        },
        "explanation": "Python backend and API experience maps directly to this role.",
    },
    {
        "role": "Full-Stack Developer",
        "skills": {
            "HTML", "CSS", "JavaScript", "React", "Angular", "Vue",
            "Node.js", "Express", "Django", "Flask", "SQL", "MongoDB",
            "Git", "GitHub",
        },
        "explanation": "Coverage across frontend, backend and databases suggests full-stack readiness.",
    },
    {
        "role": "Generative AI Engineer",
        "skills": {
            "Python", "Generative AI", "LLM", "RAG", "LangChain", "OpenAI",
            "Hugging Face", "Transformers", "PyTorch", "TensorFlow",
        },
        "explanation": "LLM, RAG and generative-AI framework experience fits this emerging role.",
    },
]


def missing_keyword_recommendations(missing_keywords: Sequence[str]) -> Dict:
    """Build recommendations around missing JD keywords."""
    items = [
        f"Add '{keyword}' to your resume (skills, projects or experience) only if you genuinely have experience with it."
        for keyword in missing_keywords
    ]
    return {
        "priority": "low" if not items else ("high" if len(items) > 5 else "medium"),
        "message": (
            "All key job-description keywords are present in your resume."
            if not items
            else f"Your resume is missing {len(items)} job-description keyword(s)."
        ),
        "items": items,
    }


def weak_section_recommendations(parsed_resume: Dict) -> List[str]:
    """Identify weak or missing resume sections."""
    weak: List[str] = []
    if not parsed_resume.get("summary"):
        weak.append(
            "Add a 2–3 line professional summary at the top highlighting your key skills and career focus."
        )
    if not parsed_resume.get("projects"):
        weak.append(
            "Add a Projects section describing what you built, the tech stack and measurable outcomes."
        )
    if not parsed_resume.get("certifications"):
        weak.append(
            "Add relevant certifications or online courses to strengthen your profile."
        )
    if not parsed_resume.get("experience"):
        weak.append(
            "Add internships, freelance work or relevant experience with impact-focused bullet points."
        )
    if parsed_resume.get("word_count", 0) and parsed_resume["word_count"] < 150:
        weak.append(
            "Your resume is quite short — add detail to projects and experience to give reviewers more evidence."
        )
    return weak


def project_improvement_recommendations(projects: Sequence[str]) -> List[str]:
    """Suggest concrete improvements to project descriptions."""
    if not projects:
        return [
            "No projects were detected. Add 2–3 projects with clear descriptions, technologies and results."
        ]

    tips: List[str] = []
    for project in projects:
        text = str(project)
        lower = text.lower()
        if not any(verb in lower for verb in ("built", "developed", "created", "implemented", "designed")):
            tips.append(f"Start '{text[:70]}' with a strong action verb (built, developed, implemented).")
        if not any(char.isdigit() for char in text):
            tips.append(f"Add measurable results to '{text[:70]}' (e.g. accuracy, users, latency).")
        if len(text.split()) < 8:
            tips.append(f"Expand '{text[:70]}' with the problem, your approach and the tech stack.")
    return tips or ["Your project descriptions look clear — keep adding measurable outcomes where possible."]


def summary_improvement_recommendations(
    parsed_resume: Dict, missing_skills: Sequence[str]
) -> List[str]:
    """Suggest professional-summary improvements."""
    summary = parsed_resume.get("summary") or ""
    tips: List[str] = []
    if not summary:
        tips.append("Write a 2–3 line professional summary at the top of your resume.")
    elif len(summary.split()) < 20:
        tips.append("Expand your summary to include key skills, experience focus and target role.")
    if missing_skills:
        examples = ", ".join(missing_skills[:3])
        tips.append(
            f"Mention relevant skills such as {examples} in your summary only if you have actually used them."
        )
    return tips or ["Your professional summary looks good."]


def skills_to_learn(
    missing_skills: Sequence[str],
    jd_required_skills: Sequence[str],
    jd_preferred_skills: Sequence[str] = None,
) -> Tuple[List[str], List[str]]:
    """Split missing skills into required-first and preferred-only lists."""
    required = {canonicalize_skill(s).lower() for s in jd_required_skills}
    preferred = {canonicalize_skill(s).lower() for s in (jd_preferred_skills or [])}

    priority: List[str] = []
    secondary: List[str] = []
    for skill in missing_skills:
        key = canonicalize_skill(skill).lower()
        if key in required:
            priority.append(skill)
        elif key in preferred:
            secondary.append(skill)
    return priority, secondary


def recommend_job_roles(
    parsed_resume: Dict, skill_coverage_by_category: Dict = None
) -> List[Tuple[str, str, float, List[str]]]:
    """Rank suitable roles by the share of each role's key skills found."""
    resume_skills = {
        canonicalize_skill(s).lower() for s in parsed_resume.get("skills", []) if s
    }

    recommendations: List[Tuple[str, str, float, List[str]]] = []
    for definition in _ROLE_DEFINITIONS:
        role_skills = definition["skills"]
        matched = sorted(
            (skill for skill in role_skills if skill.lower() in resume_skills),
            key=lambda s: s.lower(),
        )
        score = round(len(matched) / len(role_skills) * 100, 2) if role_skills else 0.0
        recommendations.append(
            (definition["role"], definition["explanation"], score, matched)
        )

    recommendations.sort(key=lambda item: item[2], reverse=True)
    return recommendations


def build_summary(match_result: Dict, jd_analysis: Dict) -> str:
    """Build a short human-readable analysis summary (no fabricated claims)."""
    score = match_result.get("overall_score", 0.0)
    required = match_result.get("required_skill_count", 0)
    matched = match_result.get("matched_required_count", 0)
    missing = len(match_result.get("missing_skills", []))
    top_roles = recommend_job_roles({"skills": match_result.get("matched_skills", []) + match_result.get("additional_skills", [])})

    strongest = ", ".join(role for role, _, value, _ in top_roles[:2] if value > 0)
    focus = ", ".join(match_result.get("missing_skills", [])[:3])

    parts = [
        f"Estimated compatibility for this job description is {score:.1f}/100. ",
        f"You matched {matched} of {required} required skills",
    ]
    if missing:
        parts.append(f" and are missing {missing} required skills")
    parts.append(".")
    if strongest:
        parts.append(f" Your strongest role alignments based on detected skills are {strongest}.")
    if focus:
        parts.append(f" The highest-value gaps to address are {focus}.")
    parts.append(" Add missing items only where they reflect real experience.")
    return "".join(parts)


def build_recommendations(
    parsed_resume: Dict,
    match_result: Dict,
    jd_analysis: Dict,
    jd_required_skills: Sequence[str],
    jd_preferred_skills: Sequence[str] = None,
) -> Dict:
    """Build the complete recommendation bundle."""
    missing_skills = match_result.get("missing_skills", [])
    missing_keywords = match_result.get("missing_keywords", [])

    priority, secondary = skills_to_learn(
        missing_skills, jd_required_skills, jd_preferred_skills
    )

    return {
        "missing_keywords": missing_keyword_recommendations(missing_keywords),
        "weak_sections": weak_section_recommendations(parsed_resume),
        "project_improvements": project_improvement_recommendations(
            parsed_resume.get("projects", [])
        ),
        "summary_improvements": summary_improvement_recommendations(
            parsed_resume, missing_skills
        ),
        "skills_to_learn_priority": priority,
        "skills_to_learn_secondary": secondary,
        "job_role_recommendations": recommend_job_roles(parsed_resume),
        "analysis_summary": build_summary(match_result, jd_analysis),
    }
