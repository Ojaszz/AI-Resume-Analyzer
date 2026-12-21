"""Job description parsing: required/preferred skills, requirements, keywords.

Skill detection delegates to :mod:`modules.skill_extractor` so job descriptions
and resumes use exactly the same vocabulary and alias handling.
"""

import re
from typing import Dict, List, Set

try:  # package import (preferred)
    from .skill_extractor import (
        SKILL_CATEGORIES,
        canonicalize_skill,
        contains_skill,
        get_all_skills,
    )
except ImportError:  # direct script / flat import
    from skill_extractor import (  # type: ignore
        SKILL_CATEGORIES,
        canonicalize_skill,
        contains_skill,
        get_all_skills,
    )

ALL_SKILLS = get_all_skills()

_REQUIRED_CUES = (
    "required", "must have", "must-have", "minimum", "essential",
    "mandatory", "qualification", "you have", "proficiency", "proficient",
    "strong", "working knowledge", "experience with", "hands-on", "handson",
)
_PREFERRED_CUES = (
    "preferred", "nice to have", "nice-to-have", "bonus", "plus",
    "desired", "advantage", "good to have", "familiarity", "exposure",
    "would be a plus", "highly regarded",
)

# Words that add noise when extracting "important keywords" from headings.
_STOP_KEYWORDS = {
    "about", "about us", "about the", "responsibilities", "requirements",
    "qualifications", "what you", "who you", "our team", "the team",
    "the role", "role", "job", "description", "position", "company",
    "inc", "llc", "ltd", "you", "your", "we", "our", "us", "and", "the",
    "with", "for", "will", "are", "have", "has", "this", "that", "from",
    "skills", "experience", "education", "preferred", "required", "minimum",
    "maximum", "years", "year", "degree", "bachelor", "master", "intern",
    "internship", "candidate", "applicant", "opportunity", "apply", "email",
}


def _skills_in_line(line: str) -> List[str]:
    """Return canonical skills mentioned in one line of text."""
    return [skill for skill in ALL_SKILLS if contains_skill(line, skill)]


def extract_required_skills(jd_text: str) -> List[str]:
    """Extract required technical skills, separating them from preferred ones."""
    return analyze_job_description(jd_text)["required_skills"]


def extract_preferred_skills(jd_text: str) -> List[str]:
    """Extract preferred / nice-to-have technical skills."""
    return analyze_job_description(jd_text)["preferred_skills"]


def extract_education_requirements(jd_text: str) -> List[str]:
    """Extract education-related lines from the job description."""
    keywords = (
        "bachelor", "master", "degree", "b.tech", "m.tech", "b.sc", "m.sc",
        "bsc", "msc", "be ", "me ", "diploma", "university", "college",
        "education", "phd", "student", "pursuing",
    )
    return _extract_lines(jd_text, keywords, limit=8)


def extract_experience_requirements(jd_text: str) -> List[str]:
    """Extract experience-related lines from the job description."""
    keywords = (
        "experience", "years", "intern", "fresher", "entry", "junior",
        "senior", "worked", "role", "portfolio", "projects", "minimum",
    )
    return _extract_lines(jd_text, keywords, limit=8)


def extract_keywords(jd_text: str) -> List[str]:
    """Extract important keywords: technical skills + meaningful capitalized terms."""
    keywords: List[str] = []
    seen: Set[str] = set()

    def add(value: str) -> None:
        key = " ".join(value.split()).strip()
        if len(key) < 3 or key.lower() in seen or key.lower() in _STOP_KEYWORDS:
            return
        seen.add(key.lower())
        keywords.append(key)

    # Technical skills first (canonical display form).
    for skill in ALL_SKILLS:
        if contains_skill(jd_text, skill):
            add(skill)

    # Capitalized / slash-separated terms commonly used as JD keywords.
    for match in re.findall(
        r"\b[A-Z][A-Za-z]+(?:\.[A-Za-z]+)?\b|[A-Za-z]+/[A-Za-z]+", jd_text
    ):
        add(match)

    return keywords[:50]


def _extract_lines(text: str, keywords: tuple, limit: int = 8) -> List[str]:
    lines = []
    for raw in text.splitlines():
        line = " ".join(raw.split())
        if len(line) < 4:
            continue
        if any(keyword in line.lower() for keyword in keywords):
            if line not in lines:
                lines.append(line)
    return lines[:limit]


def _classify_skills(jd_text: str) -> tuple:
    """Classify mentioned skills as required or preferred using JD context."""
    lines = [" ".join(line.split()) for line in jd_text.splitlines()]
    required: Set[str] = set()
    preferred: Set[str] = set()
    mode = "required"  # default assumption until a preferred heading appears

    for line in lines:
        if not line:
            continue
        lower = line.lower()

        if any(cue in lower for cue in _PREFERRED_CUES):
            mode = "preferred"
        elif any(cue in lower for cue in _REQUIRED_CUES):
            mode = "required"
        elif re.match(r"^[A-Za-z /&+-]{3,50}:?$", line) and len(line.split()) <= 6:
            # A heading without requirement cues (e.g. "Responsibilities:")
            # resets the context so preferred skills don't leak into it.
            mode = "required"
            continue

        line_skills = _skills_in_line(line)
        if not line_skills:
            continue
        if mode == "preferred":
            preferred.update(line_skills)
            required.difference_update(line_skills)
        else:
            required.update(line_skills)
            preferred.difference_update(line_skills)

    # Skills only mentioned in the prose without a section heading fall back
    # to required (safer for match scoring than silently dropping them).
    for skill in ALL_SKILLS:
        if contains_skill(jd_text, skill) and skill not in required and skill not in preferred:
            required.add(skill)

    sort_key = lambda s: s.lower()
    return sorted(required, key=sort_key), sorted(preferred, key=sort_key)


def analyze_job_description(jd_text: str) -> Dict:
    """Run a full analysis and return a structured dictionary."""
    text = (jd_text or "").strip()
    required, preferred = _classify_skills(text)
    keywords = extract_keywords(text)

    return {
        "required_skills": required,
        "preferred_skills": preferred,
        "education_requirements": extract_education_requirements(text),
        "experience_requirements": extract_experience_requirements(text),
        "keywords": keywords,
        "skill_count": len(required) + len(preferred),
        "raw_text": text,
    }
