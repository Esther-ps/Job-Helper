"""Comprobaciones compartidas para cartas y currículums generados con Groq."""

from __future__ import annotations

from job_helper.application.cover_letter_generator import CoverLetterFitHints
from job_helper.application.cover_letter_grounding import (
    validate_cover_letter_grounding,
)
from job_helper.application.cover_letter_validator import validate_cover_letter_markdown
from job_helper.domain.cover_letter_prompt_sanitizer import (
    cover_letter_output_has_forbidden_pii,
)
from job_helper.domain.job_offer import JobOffer


def validate_generated_cover_letter(
    markdown: str,
    *,
    output_language: str,
    profile_text: str,
    cv_model_text: str,
    offer: JobOffer,
    fit_hints: CoverLetterFitHints | None,
) -> tuple[bool, str]:
    valid, reason = validate_cover_letter_markdown(
        markdown,
        output_language=output_language,
    )
    if not valid:
        return False, reason
    if cover_letter_output_has_forbidden_pii(markdown):
        return (
            False,
            "incluye contacto o identificadores no permitidos.",
        )
    grounded, ground_reason = validate_cover_letter_grounding(
        markdown,
        profile_text=profile_text,
        cv_model_text=cv_model_text,
        offer=offer,
        fit_hints=fit_hints,
    )
    if not grounded:
        return False, ground_reason
    return True, ""


def validate_generated_cv_body(
    markdown: str,
    *,
    profile_text: str,
    cv_model_text: str,
    offer: JobOffer,
    fit_hints: CoverLetterFitHints | None,
) -> tuple[bool, str]:
    if not markdown.strip():
        return False, "El currículum adaptado está vacío."
    if cover_letter_output_has_forbidden_pii(markdown):
        return (
            False,
            "incluye contacto o identificadores no permitidos en el cuerpo.",
        )
    grounded, ground_reason = validate_cover_letter_grounding(
        markdown,
        profile_text=profile_text,
        cv_model_text=cv_model_text,
        offer=offer,
        fit_hints=fit_hints,
    )
    if not grounded:
        return False, ground_reason
    return True, ""
