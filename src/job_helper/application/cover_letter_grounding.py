"""Contraste de la carta con perfil y oferta (sin confiar solo en el modelo)."""

from __future__ import annotations

import re

from job_helper.application.cover_letter_generator import CoverLetterFitHints
from job_helper.application.cover_letter_profile_evidence import (
    certification_claims_grounded,
    education_claims_grounded,
    mastery_objects_not_in_profile,
    years_claim_supported,
)
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.profile_stack import parse_tech_stack_for_scoring
from job_helper.domain.text_matching import normalize_text

_MASTERY_CLAIM = re.compile(
    r"\b("
    r"domino|dominio|experto|expert|proficient|skilled|solid experience|"
    r"amplia experiencia|experiencia sólida|years of experience|"
    r"cuento con|poseo|tengo experiencia"
    r")\b",
    re.IGNORECASE,
)
_LEARNING_QUALIFIER = re.compile(
    r"\b(en aprendizaje|learning|familiariz|conocimientos básicos|básico)\b",
    re.IGNORECASE,
)
_POSITIVE_NEAR_UNMET = re.compile(
    r"\b(cumplo|satisfaco|domino|experiencia en|experience in|skilled in)\b",
    re.IGNORECASE,
)
_WINDOW = 80
_UNMET_MIN_LEN = 8


def validate_cover_letter_grounding(
    letter: str,
    *,
    profile_text: str,
    cv_model_text: str = "",
    offer: JobOffer,
    fit_hints: CoverLetterFitHints | None,
) -> tuple[bool, str]:
    del offer
    normalized_letter = normalize_text(letter)
    if not normalized_letter:
        return False, "La carta está vacía."
    stack = parse_tech_stack_for_scoring(profile_text)
    mastered = {normalize_text(skill) for skill in stack.mastered if skill.strip()}
    learning = {normalize_text(skill) for skill in stack.learning if skill.strip()}
    if not _learning_not_presented_as_mastered(
        letter,
        learning=learning,
        mastered=mastered,
    ):
        return (
            False,
            "La carta presenta una competencia en aprendizaje como dominada.",
        )
    if fit_hints and not _unmet_not_claimed_as_met(letter, fit_hints=fit_hints):
        return (
            False,
            "La carta afirma cubrir un requisito que el perfil no respalda.",
        )
    invented = mastery_objects_not_in_profile(
        letter,
        profile_text=profile_text,
        cv_model_text=cv_model_text,
    )
    if invented:
        return (
            False,
            "La carta atribuye competencias sin respaldo en el perfil.",
        )
    if not years_claim_supported(
        letter,
        profile_text=profile_text,
        cv_model_text=cv_model_text,
    ):
        return (
            False,
            "La carta menciona años de experiencia no respaldados por el perfil.",
        )
    if not certification_claims_grounded(
        letter,
        profile_text=profile_text,
        cv_model_text=cv_model_text,
    ):
        return (
            False,
            "La carta menciona certificaciones no respaldadas por el perfil.",
        )
    if not education_claims_grounded(
        letter,
        profile_text=profile_text,
        cv_model_text=cv_model_text,
    ):
        return (
            False,
            "La carta menciona formación no respaldada por el perfil.",
        )
    return True, ""


def _learning_not_presented_as_mastered(
    letter: str,
    *,
    learning: set[str],
    mastered: set[str],
) -> bool:
    letter_lower = letter.lower()
    for skill in learning:
        if not skill or skill in mastered:
            continue
        needle = skill.lower()
        start_at = 0
        while True:
            index = letter_lower.find(needle, start_at)
            if index < 0:
                break
            start = max(0, index - _WINDOW)
            end = min(len(letter), index + len(needle) + _WINDOW)
            window = letter[start:end]
            if not _LEARNING_QUALIFIER.search(window) and _MASTERY_CLAIM.search(
                window,
            ):
                return False
            start_at = index + len(needle)
    return True


def _unmet_not_claimed_as_met(
    letter: str,
    *,
    fit_hints: CoverLetterFitHints,
) -> bool:
    letter_lower = letter.lower()
    for phrase in fit_hints.unmet_requirements:
        norm = normalize_text(phrase)
        if len(norm) < _UNMET_MIN_LEN:
            continue
        needle = norm.lower()
        start_at = 0
        while True:
            index = letter_lower.find(needle, start_at)
            if index < 0:
                break
            start = max(0, index - _WINDOW)
            end = min(len(letter), index + len(needle) + _WINDOW)
            if _POSITIVE_NEAR_UNMET.search(letter[start:end]):
                return False
            start_at = index + len(needle)
    return True
