"""Caso de uso: generar currículum adaptado sin tocar puntuaciones ni historial."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from job_helper.application.adapted_cv_errors import AdaptedCvServiceError
from job_helper.application.adapted_cv_generator import (
    AdaptedCvGenerator,
    AdaptedCvInsufficientInfo,
    AdaptedCvText,
)
from job_helper.application.adapted_cv_grounding import validate_adapted_cv_content
from job_helper.application.cover_letter_language import cover_letter_output_language
from job_helper.application.cover_letter_service import build_fit_hints
from job_helper.application.cv_photo_validation import (
    is_valid_cv_photo_file,
    resolve_valid_cv_photo_path,
)
from job_helper.application.generated_document_checks import validate_generated_cv_body
from job_helper.application.notebook_safe_text import safe_notebook_message
from job_helper.application.profile_for_cover_letter import (
    profile_for_cover_letter_prompt,
)
from job_helper.domain.adapted_cv import (
    AdaptedCv,
    AdaptedCvContent,
    CvModelIdentity,
    adapted_cv_body_has_minimum_content,
    serialize_adapted_cv_markdown,
)
from job_helper.domain.criteria import Criteria
from job_helper.domain.cv_model import parse_cv_model
from job_helper.domain.offer_fit import OfferFit


@dataclass(frozen=True, slots=True)
class AdaptedCvRequest:
    fit: OfferFit
    criteria: Criteria
    profile_text: str
    cv_model_text: str
    photo_reference: str | None = None


def generate_adapted_cv(
    request: AdaptedCvRequest,
    *,
    generator: AdaptedCvGenerator,
) -> AdaptedCv | AdaptedCvInsufficientInfo:
    parsed = parse_cv_model(request.cv_model_text)
    if not adapted_cv_body_has_minimum_content(parsed):
        return AdaptedCvInsufficientInfo(
            message=(
                "El currículum modelo no tiene perfil ni experiencia suficientes. "
                "Completa cv.md antes de adaptar."
            ),
        )
    profile_for_prompt = profile_for_cover_letter_prompt(request.profile_text)
    offer = request.fit.offer
    if not offer.description.strip() and not offer.title.strip():
        return AdaptedCvInsufficientInfo(
            message="La oferta no tiene título ni descripción suficientes.",
        )
    if not parsed.body_for_prompt.strip():
        return AdaptedCvInsufficientInfo(
            message=(
                "El currículum modelo no tiene cuerpo utilizable tras quitar contacto."
            ),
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
            cv_body_for_prompt=parsed.body_for_prompt,
            section_outline=parsed.outline_for_prompt,
            fit_hints=build_fit_hints(request.fit),
            output_language=output_language,
        )
    except ValueError as exc:
        message = str(exc).strip()
        if message and ("Groq" in message or "proveedor" in message.lower()):
            raise AdaptedCvServiceError(message) from exc
        raise AdaptedCvServiceError(
            "El proveedor no devolvió un currículum válido. Inténtalo de nuevo."
        ) from exc
    if isinstance(outcome, AdaptedCvInsufficientInfo):
        return AdaptedCvInsufficientInfo(
            message=safe_notebook_message(outcome.message),
        )
    if not isinstance(outcome, AdaptedCvText):
        msg = "Respuesta inesperada del generador de currículum."
        raise AdaptedCvServiceError(msg)
    structured_ok, structured_reason = validate_adapted_cv_content(
        outcome.content,
        cv_model_text=request.cv_model_text,
        profile_text=request.profile_text,
        candidate_full_name=parsed.identity.full_name,
    )
    if not structured_ok:
        raise AdaptedCvServiceError(
            f"El currículum generado no pasó la validación: {structured_reason}"
        )
    body_markdown = _content_body_markdown(outcome.content)
    valid, reason = validate_generated_cv_body(
        body_markdown,
        profile_text=request.profile_text,
        cv_model_text=request.cv_model_text,
        offer=offer,
        fit_hints=build_fit_hints(request.fit),
    )
    if not valid:
        raise AdaptedCvServiceError(
            f"El currículum generado no pasó la validación: {reason}"
        )
    return AdaptedCv(
        identity=parsed.identity,
        content=outcome.content,
        photo_reference=request.photo_reference,
    )


def adapted_cv_markdown(cv: AdaptedCv) -> str:
    return serialize_adapted_cv_markdown(cv)


def default_cv_photo_path(project_root: Path) -> Path:
    return project_root / "cv-photo.jpg"


def resolve_cv_photo_path(project_root: Path) -> Path | None:
    return resolve_valid_cv_photo_path(project_root)


def resolve_cv_photo_reference(project_root: Path) -> str | None:
    for name in ("cv-photo.jpg", "cv-photo.png"):
        path = project_root / name
        if is_valid_cv_photo_file(path):
            return name
    return None


def _content_body_markdown(content: AdaptedCvContent) -> str:
    preview = AdaptedCv(
        identity=CvModelIdentity(full_name="", contact_lines=()),
        content=content,
    )
    return serialize_adapted_cv_markdown(preview)
