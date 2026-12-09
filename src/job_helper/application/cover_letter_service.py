"""Caso de uso: generar carta de presentación sin tocar puntuaciones ni historial."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from job_helper.application.cover_letter_errors import CoverLetterServiceError
from job_helper.application.cover_letter_generator import (
    CoverLetterFitHints,
    CoverLetterGeneration,
    CoverLetterGenerator,
    CoverLetterInsufficientInfo,
    CoverLetterText,
)
from job_helper.application.cover_letter_language import cover_letter_output_language
from job_helper.application.generated_document_checks import (
    validate_generated_cover_letter,
)
from job_helper.application.notebook_safe_text import safe_notebook_message
from job_helper.application.profile_for_cover_letter import (
    profile_for_cover_letter_prompt,
)
from job_helper.domain.criteria import Criteria
from job_helper.domain.offer_fit import ExplanationStatus, OfferFit
from job_helper.domain.sensitive_text import strip_control_characters


@dataclass(frozen=True, slots=True)
class CoverLetterRequest:
    fit: OfferFit
    criteria: Criteria
    profile_text: str
    template_reference: str
    cv_model_text: str = ""


def load_cover_letter_template(path: Path) -> str:
    if not path.is_file():
        msg = "No se encontró la plantilla de carta de presentación en el proyecto."
        raise CoverLetterServiceError(msg)
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise CoverLetterServiceError(
            "No se pudo leer la plantilla de carta de presentación."
        ) from exc


def build_fit_hints(fit: OfferFit) -> CoverLetterFitHints | None:
    fields = fit.explanation_fields
    if all(
        status is ExplanationStatus.NOT_EVALUATED
        for status in (
            fields.explanation,
            fields.strengths,
            fields.unmet_requirements,
        )
    ):
        return None
    explanation = _safe_hint_text(fit.explanation)
    strengths = tuple(_safe_hint_phrase(item) for item in fit.strengths if item.strip())
    unmet = tuple(
        _safe_hint_phrase(item) for item in fit.unmet_requirements if item.strip()
    )
    if not explanation and not strengths and not unmet:
        return None
    return CoverLetterFitHints(
        explanation=explanation,
        strengths=strengths,
        unmet_requirements=unmet,
    )


def generate_cover_letter(
    request: CoverLetterRequest,
    *,
    generator: CoverLetterGenerator,
) -> CoverLetterGeneration:
    profile_for_prompt = profile_for_cover_letter_prompt(request.profile_text)
    if not profile_for_prompt.strip():
        return CoverLetterInsufficientInfo(
            message=(
                "Completa tu perfil (apartados distintos del resumen) "
                "antes de generar la carta."
            ),
        )
    offer = request.fit.offer
    if not offer.description.strip() and not offer.title.strip():
        return CoverLetterInsufficientInfo(
            message="La oferta no tiene título ni descripción suficientes.",
        )
    output_language = cover_letter_output_language(
        offer,
        accepted_languages=request.criteria.accepted_languages,
    )
    try:
        outcome = generator.generate(
            offer,
            criteria=request.criteria,
            profile_for_prompt=profile_for_prompt,
            fit_hints=build_fit_hints(request.fit),
            template_reference=request.template_reference,
            output_language=output_language,
        )
    except ValueError as exc:
        message = str(exc).strip()
        if message and ("Groq" in message or "proveedor" in message.lower()):
            raise CoverLetterServiceError(message) from exc
        raise CoverLetterServiceError(
            "El proveedor no devolvió una carta válida. Inténtalo de nuevo."
        ) from exc
    if isinstance(outcome, CoverLetterInsufficientInfo):
        return CoverLetterInsufficientInfo(
            message=safe_notebook_message(outcome.message),
        )
    valid, reason = validate_generated_cover_letter(
        outcome.markdown,
        output_language=output_language,
        profile_text=request.profile_text,
        cv_model_text=request.cv_model_text,
        offer=offer,
        fit_hints=build_fit_hints(request.fit),
    )
    if not valid:
        raise CoverLetterServiceError(
            f"La carta generada no pasó la validación: {reason}"
        )
    return CoverLetterText(markdown=strip_control_characters(outcome.markdown))


def _safe_hint_text(value: str) -> str:
    from job_helper.domain.sensitive_text import contains_forbidden_sensitive_text

    cleaned = strip_control_characters(value)
    if not cleaned or contains_forbidden_sensitive_text(cleaned):
        return ""
    return cleaned


def _safe_hint_phrase(value: str) -> str:
    return _safe_hint_text(value)
