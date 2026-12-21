"""PDF resume parsing with PyMuPDF and heuristic section extraction.

The parser is deliberately dependency-light and local: no external APIs are
used. Invalid, encrypted and scanned/image-only PDFs return a clear error
message instead of crashing the application.
"""

import re
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

try:  # PyMuPDF >= 1.24 exposes the modern module name
    import pymupdf as fitz
except ImportError:  # older releases
    import fitz  # type: ignore

try:  # package import (preferred)
    from .skill_extractor import canonicalize_skill, extract_skills_by_category
except ImportError:  # direct script / flat import
    from skill_extractor import (  # type: ignore
        canonicalize_skill,
        extract_skills_by_category,
    )

SECTION_HEADINGS = {
    "summary": ("professional summary", "summary", "profile", "objective", "about me"),
    "education": ("education", "academic background", "academics", "qualifications"),
    "experience": (
        "work experience", "professional experience", "experience",
        "employment", "internships", "work history",
    ),
    "projects": ("projects", "project experience", "technical projects", "project work"),
    "certifications": ("certifications", "certificates", "licenses", "courses"),
    "skills": ("technical skills", "skills", "technologies", "tech stack"),
}

_ALL_HEADING_NAMES = tuple(
    name for names in SECTION_HEADINGS.values() for name in names
)


def extract_text_from_pdf(source) -> Tuple[str, Optional[str]]:
    """Extract all readable text from a PDF file/path/stream.

    Returns ``(text, error_message)``. ``error_message`` is ``None`` on success.
    Handles invalid, encrypted and scanned PDFs gracefully.
    """
    try:
        if isinstance(source, (bytes, bytearray)):
            doc = fitz.open(stream=bytes(source), filetype="pdf")
        elif hasattr(source, "read"):
            doc = fitz.open(stream=source.read(), filetype="pdf")
        else:
            doc = fitz.open(str(source))
    except Exception as exc:
        return "", f"Could not open this file as a PDF: {exc}"

    try:
        if getattr(doc, "needs_pass", False):
            return "", (
                "This PDF is password-protected. Remove the password protection "
                "and upload the file again."
            )

        text_parts: List[str] = []
        for page_number in range(len(doc)):
            try:
                page = doc.load_page(page_number)
                text_parts.append(page.get_text("text") or "")
            except Exception as exc:
                text_parts.append(f"\n[Error reading page {page_number + 1}: {exc}]")
        full_text = "\n".join(text_parts).strip()
    finally:
        doc.close()

    if len(full_text) < 30:
        return full_text, (
            "No readable text was found in this PDF. It appears to be a scanned "
            "or image-based document. OCR is required before analysis — convert "
            "it with a tool such as Tesseract (pytesseract) or use a text-based "
            "PDF export, then upload the result."
        )

    return full_text, None


def extract_email(text: str) -> Optional[str]:
    """Extract the first email address found in the text."""
    match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text or "")
    return match.group(0) if match else None


def extract_phone(text: str) -> Optional[str]:
    """Extract the first plausible phone number found in the text."""
    # Match a run of digits separated by spaces, dots, dashes or parentheses,
    # then validate the total digit count (10–15 for international numbers).
    for match in re.finditer(r"\+?\d[\d\s().\-]{6,22}\d", text or ""):
        candidate = re.sub(r"\s+", " ", match.group(0)).strip(" .-()")
        digits = re.sub(r"\D", "", candidate)
        if 10 <= len(digits) <= 15:
            return candidate
    return None


def _looks_like_heading(line: str) -> bool:
    cleaned = line.strip().strip(":").strip()
    if not cleaned or len(cleaned) > 60:
        return False
    lower = cleaned.lower()
    if any(lower == name or lower.startswith(name) for name in _ALL_HEADING_NAMES):
        return True
    if cleaned.isupper() and len(cleaned.split()) <= 6:
        return True
    return bool(re.match(r"^[A-Za-z][A-Za-z &/+-]{2,40}:$", line.strip()))


def _section_lines(text: str, section_name: str, max_lines: int = 12) -> List[str]:
    """Return content lines belonging to a named section."""
    lines = (text or "").splitlines()
    names = SECTION_HEADINGS[section_name]

    for index, line in enumerate(lines):
        cleaned = line.strip().strip(":").strip().lower()
        if not any(cleaned == name or cleaned.startswith(name) for name in names):
            continue

        content: List[str] = []
        for following in lines[index + 1:]:
            stripped = " ".join(following.split())
            if not stripped:
                continue
            if _looks_like_heading(stripped):
                break
            content.append(stripped)
            if len(content) >= max_lines:
                break
        if content:
            return content
    return []


def _keyword_lines(text: str, keywords: Sequence[str], limit: int = 8) -> List[str]:
    lines = []
    for raw in (text or "").splitlines():
        line = " ".join(raw.split())
        if len(line) >= 4 and any(k in line.lower() for k in keywords):
            if line not in lines:
                lines.append(line)
    return lines[:limit]


def extract_name(text: str) -> Optional[str]:
    """Heuristically detect the candidate name from the top of the resume."""
    lines = [" ".join(line.split()) for line in (text or "").splitlines() if line.strip()]
    for line in lines[:25]:
        lower = line.lower()
        if "@" in line or "http" in lower or re.search(r"\d{3,}", line):
            continue
        if _looks_like_heading(line) or line.endswith(":"):
            continue
        if any(name in lower for name in _ALL_HEADING_NAMES):
            continue
        tokens = line.split()
        if 2 <= len(tokens) <= 5 and all(re.fullmatch(r"[A-Za-z.'-]+", t) for t in tokens):
            return line
    return lines[0] if lines else None


def extract_summary(text: str) -> str:
    """Extract the professional summary / objective section."""
    summary_lines = _section_lines(text, "summary", max_lines=8)
    if summary_lines:
        return " ".join(summary_lines)
    return ""


def extract_education(text: str) -> List[str]:
    """Extract education information."""
    section = _section_lines(text, "education", max_lines=8)
    if section:
        return section
    return _keyword_lines(
        text,
        (
            "bachelor", "master", "b.tech", "m.tech", "b.sc", "m.sc",
            "bsc", "msc", "be ", "me ", "degree", "university", "college",
            "institute", "diploma", "school",
        ),
    )


def extract_experience(text: str) -> List[str]:
    """Extract work experience / internship information."""
    section = _section_lines(text, "experience", max_lines=10)
    if section:
        return section
    return _keyword_lines(
        text,
        (
            "experience", "intern", "worked", "developer", "engineer",
            "analyst", "position", "role", "company", "employment",
        ),
    )


def extract_projects(text: str) -> List[str]:
    """Extract project descriptions."""
    section = _section_lines(text, "projects", max_lines=10)
    if section:
        return section
    return _keyword_lines(
        text, ("project", "built", "developed", "created", "implemented"),
    )


def extract_certifications(text: str) -> List[str]:
    """Extract certifications / courses."""
    section = _section_lines(text, "certifications", max_lines=8)
    if section:
        return section
    return _keyword_lines(
        text, ("certification", "certified", "certificate", "badge", "course"),
    )


def extract_skills(
    text: str, skill_keywords: Optional[Iterable[str]] = None
) -> List[str]:
    """Extract canonical technical skills present in the resume text."""
    _, skills = extract_skills_by_category(text or "")
    if skill_keywords is not None:
        allowed = {canonicalize_skill(s).lower() for s in skill_keywords}
        skills = [skill for skill in skills if skill.lower() in allowed]
    return skills


def parse_resume(
    file_path, skill_keywords: Optional[Iterable[str]] = None
) -> Dict:
    """Parse a PDF resume and return a structured dictionary of extracted info."""
    text, error = extract_text_from_pdf(file_path)
    categorized, skills = extract_skills_by_category(text) if text else ({}, [])
    if skill_keywords is not None and text:
        allowed = {canonicalize_skill(s).lower() for s in skill_keywords}
        skills = [skill for skill in skills if skill.lower() in allowed]
        categorized = {
            category: [s for s in cat_skills if s in skills]
            for category, cat_skills in categorized.items()
            if any(s in skills for s in cat_skills)
        }

    return {
        "raw_text": text,
        "error": error,
        "name": extract_name(text) if text else None,
        "email": extract_email(text) if text else None,
        "phone": extract_phone(text) if text else None,
        "summary": extract_summary(text) if text else "",
        "education": extract_education(text) if text else [],
        "skills": skills,
        "skills_by_category": categorized,
        "experience": extract_experience(text) if text else [],
        "projects": extract_projects(text) if text else [],
        "certifications": extract_certifications(text) if text else [],
        "word_count": len(text.split()) if text else 0,
    }
