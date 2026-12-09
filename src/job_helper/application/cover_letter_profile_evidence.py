"""Evidencia del perfil para contrastar afirmaciones de la carta."""

from __future__ import annotations

import re

from job_helper.domain.profile_stack import parse_tech_stack_for_scoring
from job_helper.domain.text_matching import normalize_text

_YEAR_IN_LETTER = re.compile(
    r"\b(\d{1,2})\+?\s*(?:años?|years?)\s+(?:de\s+)?(?:experiencia|experience)\b",
    re.IGNORECASE,
)
_MORE_YEARS = re.compile(
    r"\b(?:más de|more than|over)\s+(\d{1,2})\s*(?:años?|years?)\b",
    re.IGNORECASE,
)
_YEARS_IN_PROFILE = re.compile(r"\b(\d{1,2})\+?\s*(?:años?|years?)\b", re.IGNORECASE)
_CERT_CLAIM = re.compile(
    r"\b(?:certificad[oa]s?|certified|certification|titulación)\b",
    re.IGNORECASE,
)
_EDU_CLAIM = re.compile(
    r"\b(?:licenciatur[ao]|grado|máster|master|postgrado|doctorado|"
    r"ingenier[íi]a|diplomatura|degree in|bachelor|bsc|msc|phd)\b",
    re.IGNORECASE,
)
_MASTERY_OBJECT = re.compile(
    r"\b(?:experiencia en|experience in|domino|skilled in|proficient in|"
    r"expert in|experto en|experiencia con|experience with)\s+"
    r"([a-z0-9+#][\w\s+#.-]{2,48}?)(?=[,.;:\n]| y | and |\bcon\b|\bwith\b|$)",
    re.IGNORECASE,
)
_STOPWORDS = frozenset(
    normalize_text(word)
    for word in (
        "trabajo",
        "trabajar",
        "equipo",
        "empresa",
        "puesto",
        "rol",
        "role",
        "remote",
        "remoto",
        "proyecto",
        "proyectos",
        "desarrollo",
        "software",
        "tecnología",
        "technology",
        "sector",
        "candidatura",
        "oferta",
        "requisitos",
        "requirements",
        "comunicación",
        "communication",
        "gestión",
        "management",
        "liderazgo",
        "leadership",
    )
)


def normalized_profile_corpus(
    profile_text: str,
    *,
    cv_model_text: str = "",
) -> str:
    combined = profile_text
    if cv_model_text.strip():
        combined = f"{profile_text}\n{cv_model_text}"
    return normalize_text(combined)


def profile_year_numbers(profile_text: str) -> set[int]:
    return {int(match.group(1)) for match in _YEARS_IN_PROFILE.finditer(profile_text)}


def claimed_experience_years(letter: str) -> list[int]:
    claimed: list[int] = []
    for pattern in (_YEAR_IN_LETTER, _MORE_YEARS):
        claimed.extend(int(match.group(1)) for match in pattern.finditer(letter))
    return claimed


def years_claim_supported(
    letter: str,
    *,
    profile_text: str,
    cv_model_text: str = "",
) -> bool:
    claimed = claimed_experience_years(letter)
    if not claimed:
        return True
    available = profile_year_numbers(profile_text)
    if cv_model_text.strip():
        available |= profile_year_numbers(cv_model_text)
    if not available:
        return False
    return all(any(year >= claim for year in available) for claim in claimed)


def certification_claims_grounded(
    letter: str,
    *,
    profile_text: str,
    cv_model_text: str = "",
) -> bool:
    corpus = normalized_profile_corpus(profile_text, cv_model_text=cv_model_text)
    for match in _CERT_CLAIM.finditer(letter):
        start = max(0, match.start() - 20)
        end = min(len(letter), match.end() + 100)
        segment = letter[start:end]
        tokens = _meaningful_tokens(segment)
        if not tokens:
            continue
        if not any(token in corpus for token in tokens):
            return False
    return True


def education_claims_grounded(
    letter: str,
    *,
    profile_text: str,
    cv_model_text: str = "",
) -> bool:
    corpus = normalized_profile_corpus(profile_text, cv_model_text=cv_model_text)
    for match in _EDU_CLAIM.finditer(letter):
        start = match.start()
        end = min(len(letter), match.end() + 80)
        segment = letter[start:end]
        tokens = [t for t in _meaningful_tokens(segment) if len(t) >= 5]
        if len(tokens) < 1:
            continue
        hits = sum(1 for token in tokens if token in corpus)
        if hits < 1:
            return False
    return True


def mastery_objects_not_in_profile(
    letter: str,
    *,
    profile_text: str,
    cv_model_text: str = "",
) -> list[str]:
    corpus = normalized_profile_corpus(profile_text, cv_model_text=cv_model_text)
    stack = parse_tech_stack_for_scoring(profile_text)
    allowed = {
        normalize_text(skill) for skill in stack.mastered + stack.learning if skill
    }
    invented: list[str] = []
    for match in _MASTERY_OBJECT.finditer(letter):
        phrase = normalize_text(match.group(1))
        if len(phrase) < 4 or phrase in _STOPWORDS:
            continue
        if phrase in corpus or any(
            part in corpus for part in phrase.split() if len(part) >= 5
        ):
            continue
        if phrase in allowed or any(part in allowed for part in phrase.split()):
            continue
        if _phrase_covered_by_stack(phrase, allowed):
            continue
        invented.append(match.group(1).strip())
    return invented


def _phrase_covered_by_stack(phrase: str, allowed: set[str]) -> bool:
    parts = [part for part in phrase.split() if len(part) >= 3]
    if not parts:
        return False
    return all(
        part in allowed or any(part in skill for skill in allowed) for part in parts
    )


def _meaningful_tokens(text: str) -> list[str]:
    raw = re.findall(r"[a-z0-9]{4,}", normalize_text(text))
    return [token for token in raw if token not in _STOPWORDS]
