"""Generación por lote de carta y CV para ofertas que superan el umbral."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from job_helper.application.adapted_cv_errors import (
    AdaptedCvMissingModelError,
    AdaptedCvServiceError,
    user_message_for_adapted_cv_exception,
)
from job_helper.application.adapted_cv_generator import (
    AdaptedCvGenerator,
    AdaptedCvInsufficientInfo,
)
from job_helper.application.adapted_cv_service import (
    AdaptedCvRequest,
    adapted_cv_markdown,
    generate_adapted_cv,
)
from job_helper.application.cover_letter_errors import (
    CoverLetterServiceError,
    OfferExportOverwriteDeniedError,
    user_message_for_cover_letter_exception,
)
from job_helper.application.cover_letter_generator import (
    CoverLetterGenerator,
    CoverLetterInsufficientInfo,
    CoverLetterText,
)
from job_helper.application.cover_letter_language import cover_letter_output_language
from job_helper.application.cover_letter_service import (
    CoverLetterRequest,
    generate_cover_letter,
)
from job_helper.application.cv_pdf_renderer import CvPdfRenderer
from job_helper.application.offer_document_export import (
    default_cover_letter_path,
    default_cv_markdown_path,
    default_cv_pdf_path,
    export_offer_markdown,
    export_offer_pdf,
    migrate_flat_cover_letter_if_present,
)
from job_helper.domain.adapted_cv import AdaptedCv
from job_helper.domain.criteria import Criteria
from job_helper.domain.offer_fit import OfferFit

_PDF_RENDER_FAILURE = "No se pudo generar el PDF del currículum."
_PDF_STALE_AFTER_MD = (
    "El Markdown del CV se actualizó, pero el PDF anterior sigue en disco. "
    "Confirma la sobrescritura para sustituirlo."
)
_PDF_STALE_ON_FAILURE = (
    "No se pudo generar un PDF nuevo; se mantiene el fichero PDF anterior."
)


@dataclass(frozen=True, slots=True)
class DocumentWriteResult:
    linkedin_id: str
    cover_letter_path: Path | None = None
    cover_letter_error: str | None = None
    cover_letter_insufficient: str | None = None
    cover_letter_preserved: bool = False
    cv_path: Path | None = None
    cv_pdf_path: Path | None = None
    cv_error: str | None = None
    cv_pdf_error: str | None = None
    cv_insufficient: str | None = None
    cv_missing_model: bool = False
    cv_markdown_preserved: bool = False
    cv_pdf_preserved_stale: bool = False


def generate_offer_documents(
    fits: tuple[OfferFit, ...],
    *,
    fit_threshold: int,
    criteria: Criteria,
    profile_text: str,
    cv_model_text: str | None,
    cover_letter_template: str,
    data_dir: Path,
    cover_letter_generator: CoverLetterGenerator | None,
    adapted_cv_generator: AdaptedCvGenerator | None,
    cv_pdf_renderer: CvPdfRenderer | None = None,
    allow_overwrite: bool,
    photo_reference: str | None = None,
    cv_photo_path: Path | None = None,
) -> tuple[DocumentWriteResult, ...]:
    qualifying = tuple(fit for fit in fits if fit.score >= fit_threshold)
    results: list[DocumentWriteResult] = []
    for fit in qualifying:
        migrate_flat_cover_letter_if_present(data_dir, fit.offer.linkedin_id)
        results.append(
            _generate_for_offer(
                fit,
                criteria=criteria,
                profile_text=profile_text,
                cv_model_text=cv_model_text,
                cover_letter_template=cover_letter_template,
                data_dir=data_dir,
                cover_letter_generator=cover_letter_generator,
                adapted_cv_generator=adapted_cv_generator,
                cv_pdf_renderer=cv_pdf_renderer,
                allow_overwrite=allow_overwrite,
                photo_reference=photo_reference,
                cv_photo_path=cv_photo_path,
            ),
        )
    return tuple(results)


def _generate_for_offer(
    fit: OfferFit,
    *,
    criteria: Criteria,
    profile_text: str,
    cv_model_text: str | None,
    cover_letter_template: str,
    data_dir: Path,
    cover_letter_generator: CoverLetterGenerator | None,
    adapted_cv_generator: AdaptedCvGenerator | None,
    cv_pdf_renderer: CvPdfRenderer | None,
    allow_overwrite: bool,
    photo_reference: str | None,
    cv_photo_path: Path | None,
) -> DocumentWriteResult:
    offer_id = fit.offer.linkedin_id
    output_language = cover_letter_output_language(
        fit.offer,
        accepted_languages=criteria.accepted_languages,
    )
    cl_path: Path | None = None
    cl_error: str | None = None
    cl_insufficient: str | None = None
    cl_preserved = False
    cv_path: Path | None = None
    cv_pdf_path: Path | None = None
    cv_error: str | None = None
    cv_pdf_error: str | None = None
    cv_insufficient: str | None = None
    cv_missing_model = False
    cv_md_preserved = False
    cv_pdf_stale = False

    cl_target = default_cover_letter_path(data_dir, offer_id)
    cv_md_target = default_cv_markdown_path(data_dir, offer_id)
    pdf_target = default_cv_pdf_path(data_dir, offer_id)

    if cover_letter_generator is None:
        cl_error = (
            "Groq no está configurado. Añade GROQ_API_KEY y GROQ_MODEL al .env "
            "para generar cartas."
        )
    elif cl_target.is_file() and not allow_overwrite:
        cl_preserved = True
    else:
        try:
            cl_outcome = generate_cover_letter(
                CoverLetterRequest(
                    fit=fit,
                    criteria=criteria,
                    profile_text=profile_text,
                    template_reference=cover_letter_template,
                    cv_model_text=cv_model_text or "",
                ),
                generator=cover_letter_generator,
            )
        except CoverLetterServiceError as exc:
            cl_error = user_message_for_cover_letter_exception(exc)
        else:
            if isinstance(cl_outcome, CoverLetterInsufficientInfo):
                cl_insufficient = cl_outcome.message
            elif isinstance(cl_outcome, CoverLetterText):
                try:
                    export_offer_markdown(
                        cl_target,
                        cl_outcome.markdown,
                        allow_overwrite=allow_overwrite,
                    )
                except OfferExportOverwriteDeniedError:
                    cl_preserved = True
                    cl_error = None
                except CoverLetterServiceError as exc:
                    cl_error = exc.message
                else:
                    cl_path = cl_target

    if cv_model_text is None:
        cv_missing_model = True
        cv_error = (
            "No se encontró el currículum modelo. Copia cv.example.md a cv.md "
            "en la raíz del proyecto."
        )
    elif adapted_cv_generator is None:
        cv_error = (
            "Groq no está configurado. Añade GROQ_API_KEY y GROQ_MODEL al .env "
            "para generar el currículum."
        )
    elif cv_md_target.is_file() and not allow_overwrite:
        cv_md_preserved = True
    else:
        try:
            cv_outcome = generate_adapted_cv(
                AdaptedCvRequest(
                    fit=fit,
                    criteria=criteria,
                    profile_text=profile_text,
                    cv_model_text=cv_model_text,
                    photo_reference=photo_reference,
                ),
                generator=adapted_cv_generator,
            )
        except AdaptedCvMissingModelError as exc:
            cv_missing_model = True
            cv_error = exc.message
        except AdaptedCvServiceError as exc:
            cv_error = user_message_for_adapted_cv_exception(exc)
        else:
            if isinstance(cv_outcome, AdaptedCvInsufficientInfo):
                cv_insufficient = cv_outcome.message
            elif isinstance(cv_outcome, AdaptedCv):
                try:
                    export_offer_markdown(
                        cv_md_target,
                        adapted_cv_markdown(cv_outcome),
                        allow_overwrite=allow_overwrite,
                    )
                except OfferExportOverwriteDeniedError:
                    cv_md_preserved = True
                except CoverLetterServiceError as exc:
                    cv_error = exc.message
                else:
                    cv_path = cv_md_target
                    cv_pdf_stale, cv_pdf_error, cv_pdf_path = _write_cv_pdf(
                        cv_outcome,
                        pdf_target=pdf_target,
                        cv_pdf_renderer=cv_pdf_renderer,
                        allow_overwrite=allow_overwrite,
                        cv_photo_path=cv_photo_path,
                        output_language=output_language,
                    )

    if cv_md_preserved and pdf_target.is_file():
        cv_pdf_stale = True

    return DocumentWriteResult(
        linkedin_id=offer_id,
        cover_letter_path=cl_path,
        cover_letter_error=cl_error,
        cover_letter_insufficient=cl_insufficient,
        cover_letter_preserved=cl_preserved,
        cv_path=cv_path,
        cv_pdf_path=cv_pdf_path,
        cv_error=cv_error,
        cv_pdf_error=cv_pdf_error,
        cv_insufficient=cv_insufficient,
        cv_missing_model=cv_missing_model,
        cv_markdown_preserved=cv_md_preserved,
        cv_pdf_preserved_stale=cv_pdf_stale,
    )


def _write_cv_pdf(
    cv_outcome: AdaptedCv,
    *,
    pdf_target: Path,
    cv_pdf_renderer: CvPdfRenderer | None,
    allow_overwrite: bool,
    cv_photo_path: Path | None,
    output_language: str,
) -> tuple[bool, str | None, Path | None]:
    if cv_pdf_renderer is None:
        return False, None, None
    had_prior_pdf = pdf_target.is_file()
    pdf_bytes: bytes | None = None
    render_error: str | None = None
    try:
        pdf_bytes = cv_pdf_renderer.render(
            cv_outcome,
            photo_path=cv_photo_path,
            output_language=output_language,
        )
    except Exception:
        render_error = _PDF_RENDER_FAILURE
    if render_error is not None or pdf_bytes is None:
        if had_prior_pdf:
            return True, _PDF_STALE_ON_FAILURE, None
        return False, render_error or _PDF_RENDER_FAILURE, None
    try:
        export_offer_pdf(pdf_target, pdf_bytes, allow_overwrite=allow_overwrite)
    except OfferExportOverwriteDeniedError as exc:
        return True, f"{exc.message} {_PDF_STALE_AFTER_MD}", None
    except CoverLetterServiceError as exc:
        if had_prior_pdf:
            return True, f"{exc.message} {_PDF_STALE_ON_FAILURE}", None
        return False, exc.message, None
    else:
        return False, None, pdf_target
