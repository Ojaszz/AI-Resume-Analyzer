"""Skill extraction, normalization and categorization.

Skills are stored in a canonical display form (e.g. ``"scikit-learn"``) while
matching is performed against a set of common aliases so that resumes using
``sklearn``, ``Scikit Learn`` or ``scikit-learn`` are treated as the same skill.

Matching uses token boundaries instead of naive substring checks. This avoids
false positives such as ``"ai"`` matching the word ``"chair"`` or ``"c"``
matching every word that contains the letter c.
"""

import re
from typing import Dict, Iterable, List, Sequence, Set, Tuple

# Canonical skill names grouped by category.
SKILL_CATEGORIES: Dict[str, List[str]] = {
    "Programming Languages": [
        "Python", "Java", "C++", "C", "C#", "JavaScript", "TypeScript",
        "Go", "Rust", "Ruby", "PHP", "Swift", "Kotlin", "Scala", "R",
        "MATLAB", "Shell", "Bash",
    ],
    "Web Technologies": [
        "HTML", "CSS", "React", "Angular", "Vue", "Svelte", "Node.js",
        "Express", "Django", "Flask", "FastAPI", "Spring Boot", "Laravel",
        "REST API", "GraphQL", "WebSocket", "Bootstrap", "Tailwind",
    ],
    "Databases": [
        "SQL", "NoSQL", "MongoDB", "PostgreSQL", "MySQL", "Oracle", "Redis",
        "Elasticsearch", "Cassandra", "DynamoDB", "SQLite", "MariaDB",
    ],
    "Data Science & ML": [
        "Machine Learning", "Deep Learning", "NLP", "Computer Vision",
        "TensorFlow", "Keras", "PyTorch", "scikit-learn", "pandas", "NumPy",
        "Matplotlib", "Seaborn", "Plotly", "Jupyter", "Tableau", "Power BI",
        "Excel", "Statistics", "Probability", "Data Visualization",
        "Generative AI", "LLM", "RAG", "LangChain", "OpenAI", "Hugging Face",
        "Transformers",
    ],
    "DevOps & Cloud": [
        "AWS", "Azure", "GCP", "Docker", "Kubernetes", "Jenkins", "Git",
        "GitHub", "GitLab", "Linux", "Unix", "CI/CD", "Terraform", "Ansible",
        "Airflow", "ETL", "Spark", "Hadoop", "Kafka",
    ],
}

# Common alternate spellings / abbreviations mapped to canonical names.
SKILL_ALIASES: Dict[str, str] = {
    "py": "Python",
    "js": "JavaScript",
    "ts": "TypeScript",
    "node": "Node.js",
    "nodejs": "Node.js",
    "mongo": "MongoDB",
    "postgres": "PostgreSQL",
    "postgre": "PostgreSQL",
    "sklearn": "scikit-learn",
    "scikit learn": "scikit-learn",
    "sci-kit learn": "scikit-learn",
    "torch": "PyTorch",
    "tf": "TensorFlow",
    "k8s": "Kubernetes",
    "c sharp": "C#",
    "c-sharp": "C#",
    "gen ai": "Generative AI",
    "genai": "Generative AI",
    "llms": "LLM",
    "huggingface": "Hugging Face",
    "lang chain": "LangChain",
    "restful api": "REST API",
    "rest apis": "REST API",
    "powerbi": "Power BI",
    "ms excel": "Excel",
    "microsoft excel": "Excel",
}

# Redundant short forms that should be dropped when their longer form matched.
_REDUNDANT = {("C", "C++"), ("C", "C#")}

_BOUNDARY = r"(?<![A-Za-z0-9]){term}(?![A-Za-z0-9])"


def _build_lookup() -> Dict[str, str]:
    lookup: Dict[str, str] = {}
    for skills in SKILL_CATEGORIES.values():
        for skill in skills:
            lookup[skill.lower()] = skill
    for alias, canonical in SKILL_ALIASES.items():
        lookup[alias.lower()] = canonical
    return lookup


_LOOKUP = _build_lookup()


def canonicalize_skill(skill: str) -> str:
    """Return the canonical display name for a skill string."""
    if not skill:
        return ""
    key = " ".join(str(skill).strip().lower().split())
    return _LOOKUP.get(key, str(skill).strip())


def get_skill_variants(skill: str) -> Set[str]:
    """Return every lowercase term that should match ``skill``."""
    canonical = canonicalize_skill(skill)
    variants = {canonical.lower()}
    for alias, target in SKILL_ALIASES.items():
        if target == canonical:
            variants.add(alias.lower())
    # The canonical name itself may also be an alias key with a different case.
    variants.add(canonical.lower())
    return variants


def get_all_skills() -> List[str]:
    """Return all canonical skill names as a flat list."""
    return [skill for skills in SKILL_CATEGORIES.values() for skill in skills]


def _contains_term(text: str, term: str) -> bool:
    """Check whether ``term`` appears as a standalone token in ``text``."""
    pattern = _BOUNDARY.format(term=re.escape(term.lower()))
    return re.search(pattern, text) is not None


def contains_skill(text: str, skill: str) -> bool:
    """Check text for a skill (including common aliases), safely."""
    normalized = re.sub(r"\s+", " ", str(text).lower())
    return any(_contains_term(normalized, term) for term in get_skill_variants(skill))


def extract_skills_by_category(text: str) -> Tuple[Dict[str, List[str]], List[str]]:
    """Extract skills from ``text`` grouped by category.

    Returns:
        ``(categorized, flat_list)`` where ``categorized`` maps category names
        to canonical skill names and ``flat_list`` contains every match once.
    """
    normalized = re.sub(r"\s+", " ", str(text).lower())
    all_matches: Set[str] = set()

    for skills in SKILL_CATEGORIES.values():
        for skill in skills:
            if any(_contains_term(normalized, term) for term in get_skill_variants(skill)):
                all_matches.add(skill)

    for short, long in _REDUNDANT:
        if long in all_matches:
            all_matches.discard(short)

    categorized: Dict[str, List[str]] = {}
    for category, skills in SKILL_CATEGORIES.items():
        matched = [skill for skill in skills if skill in all_matches]
        if matched:
            categorized[category] = matched

    flat = sorted(all_matches, key=lambda s: s.lower())
    return categorized, flat


def categorize_skills(skills: Iterable[str]) -> Dict[str, List[str]]:
    """Group an iterable of skill strings into known categories."""
    category_by_skill = {
        skill.lower(): category
        for category, skills in SKILL_CATEGORIES.items()
        for skill in skills
    }
    categorized: Dict[str, List[str]] = {}
    for raw in skills:
        canonical = canonicalize_skill(raw)
        category = category_by_skill.get(canonical.lower(), "Other")
        categorized.setdefault(category, []).append(canonical)
    return categorized


def compute_skill_coverage(
    resume_skills: Sequence[str], jd_required_skills: Sequence[str]
) -> Tuple[float, List[str], List[str]]:
    """Return (coverage %, matched skills, missing skills) using canonical names."""
    resume_set = {canonicalize_skill(s).lower() for s in resume_skills if s}
    required = {canonicalize_skill(s) for s in jd_required_skills if s}
    if not required:
        return 100.0, [], []

    matched = sorted(
        (skill for skill in required if skill.lower() in resume_set),
        key=lambda s: s.lower(),
    )
    missing = sorted(
        (skill for skill in required if skill.lower() not in resume_set),
        key=lambda s: s.lower(),
    )
    return round(len(matched) / len(required) * 100, 2), matched, missing
