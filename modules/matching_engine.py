"""Matching engine: TF-IDF cosine similarity + keyword and skill coverage."""

import re
from typing import Dict, List, Optional, Sequence, Tuple

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

try:  # package import (preferred)
    from .skill_extractor import canonicalize_skill, get_skill_variants
except ImportError:  # direct script / flat import
    from skill_extractor import (  # type: ignore
        canonicalize_skill,
        get_skill_variants,
    )

_BOUNDARY_TEMPLATE = r"(?<![A-Za-z0-9]){term}(?![A-Za-z0-9])"


def _term_in_text(text: str, term: str) -> bool:
    normalized = re.sub(r"\s+", " ", str(text).lower())
    pattern = _BOUNDARY_TEMPLATE.format(term=re.escape(term.lower()))
    return re.search(pattern, normalized) is not None


def compute_cosine_similarity(resume_text: str, jd_text: str) -> float:
    """Compute TF-IDF cosine similarity between resume and JD (0–100)."""
    if not resume_text or not jd_text or not str(resume_text).strip() or not str(jd_text).strip():
        return 0.0

    documents = [str(resume_text), str(jd_text)]
    for ngram_range in ((1, 2), (1, 1)):
        try:
            vectorizer = TfidfVectorizer(
                stop_words="english",
                ngram_range=ngram_range,
                sublinear_tf=True,
                strip_accents="unicode",
            )
            matrix = vectorizer.fit_transform(documents)
            if matrix.shape[1] == 0:
                continue
            similarity = cosine_similarity(matrix[0:1], matrix[1:2])[0][0]
            return round(float(similarity) * 100, 2)
        except ValueError:
            continue
        except Exception:
            return 0.0
    return 0.0


def compute_keyword_match(
    resume_text: str, jd_keywords: Sequence[str]
) -> Tuple[float, List[str], List[str]]:
    """Return (score, matched keywords, missing keywords)."""
    keywords = list(jd_keywords or [])
    if not keywords:
        return 0.0, [], []

    normalized = re.sub(r"\s+", " ", str(resume_text or "").lower())
    matched: List[str] = []
    missing: List[str] = []

    for keyword in keywords:
        variants = get_skill_variants(keyword)
        if any(_term_in_text(normalized, variant) for variant in variants):
            matched.append(keyword)
        else:
            missing.append(keyword)

    score = round(len(matched) / len(keywords) * 100, 2)
    return score, matched, missing


def compute_skill_match(
    resume_skills: Sequence[str],
    jd_required_skills: Sequence[str],
    jd_preferred_skills: Optional[Sequence[str]] = None,
) -> Dict:
    """Compare resume skills with required and preferred JD skills."""
    resume_set = {canonicalize_skill(s).lower() for s in resume_skills if s}
    required = {canonicalize_skill(s) for s in jd_required_skills if s}
    preferred = {canonicalize_skill(s) for s in (jd_preferred_skills or []) if s}

    sort_key = lambda s: s.lower()
    matched_required = sorted((s for s in required if s.lower() in resume_set), key=sort_key)
    missing_required = sorted((s for s in required if s.lower() not in resume_set), key=sort_key)
    matched_preferred = sorted((s for s in preferred if s.lower() in resume_set), key=sort_key)
    additional = sorted(
        (s for s in resume_set if s not in {r.lower() for r in required}
         and s not in {p.lower() for p in preferred}),
        key=sort_key,
    )

    required_score = round(len(matched_required) / len(required) * 100, 2) if required else 100.0
    preferred_score = round(len(matched_preferred) / len(preferred) * 100, 2) if preferred else 0.0

    return {
        "matched_required": matched_required,
        "missing_required": missing_required,
        "matched_preferred": matched_preferred,
        "additional_skills": additional,
        "required_skill_score": required_score,
        "preferred_skill_score": preferred_score,
        "required_count": len(required),
        "preferred_count": len(preferred),
        "matched_required_count": len(matched_required),
    }


def compute_overall_score(
    cosine_score: float,
    keyword_score: float,
    skill_score: float,
    weights: Optional[Dict[str, float]] = None,
) -> float:
    """Weighted 0–100 score: 40% cosine, 30% keywords, 30% skills."""
    weights = weights or {"cosine": 0.40, "keyword": 0.30, "skill": 0.30}
    overall = (
        cosine_score * weights["cosine"]
        + keyword_score * weights["keyword"]
        + skill_score * weights["skill"]
    )
    return round(max(0.0, min(100.0, overall)), 2)


def analyze_match(
    resume_text: str,
    resume_skills: Sequence[str],
    jd_text: str,
    jd_analysis: Dict,
    skill_categories: Optional[Dict] = None,
) -> Dict:
    """Run the complete matching analysis and return a structured result."""
    jd_required = jd_analysis.get("required_skills", [])
    jd_preferred = jd_analysis.get("preferred_skills", [])
    jd_keywords = jd_analysis.get("keywords", [])

    cosine_score = compute_cosine_similarity(resume_text, jd_text)
    keyword_score, matched_kw, missing_kw = compute_keyword_match(resume_text, jd_keywords)
    skill_result = compute_skill_match(resume_skills, jd_required, jd_preferred)

    overall = compute_overall_score(
        cosine_score, keyword_score, skill_result["required_skill_score"]
    )

    return {
        "overall_score": overall,
        "cosine_similarity_score": cosine_score,
        "keyword_match_score": keyword_score,
        "skill_match_score": skill_result["required_skill_score"],
        "preferred_skill_score": skill_result["preferred_skill_score"],
        "skill_coverage_percent": skill_result["required_skill_score"],
        "matched_keywords": matched_kw,
        "missing_keywords": missing_kw,
        "matched_skills": skill_result["matched_required"],
        "missing_skills": skill_result["missing_required"],
        "matched_preferred_skills": skill_result["matched_preferred"],
        "additional_skills": skill_result["additional_skills"],
        "required_skill_count": skill_result["required_count"],
        "preferred_skill_count": skill_result["preferred_count"],
        "matched_required_count": skill_result["matched_required_count"],
    }
