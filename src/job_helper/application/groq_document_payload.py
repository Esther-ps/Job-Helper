"""Construcción de payloads Groq compartidos entre documentos generados."""

from __future__ import annotations

from typing import Any

from job_helper.application.cover_letter_generator import CoverLetterFitHints
from job_helper.domain.cover_letter_prompt_sanitizer import (
    sanitize_preferences_for_cover_letter_prompt,
    sanitize_text_for_cover_letter_prompt,
)
from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.sensitive_text import redact_offer_mapping

_PROMPT_OFFER_FIELDS: tuple[str, ...] = (
    "title",
    "company",
    "location",
    "modality",
    "description",
    "seniority",
    "contract_type",
    "sector",
)


def offer_mapping_for_prompt(offer: JobOffer) -> dict[str, Any]:
    dumped = offer.model_dump(mode="json")
    return {field: dumped[field] for field in _PROMPT_OFFER_FIELDS}


def fit_hints_for_prompt(hints: CoverLetterFitHints | None) -> dict[str, Any]:
    if hints is None:
        return {"explanation": "", "strengths": [], "unmet_requirements": []}
    return {
        "explanation": sanitize_text_for_cover_letter_prompt(hints.explanation),
        "strengths": [
            sanitize_text_for_cover_letter_prompt(item)
            for item in hints.strengths
            if item.strip()
        ],
        "unmet_requirements": [
            sanitize_text_for_cover_letter_prompt(item)
            for item in hints.unmet_requirements
            if item.strip()
        ],
    }


def base_document_payload(
    *,
    offer: JobOffer,
    criteria: Criteria,
    profile_for_prompt: str,
    fit_hints: CoverLetterFitHints | None,
    output_language: str,
) -> dict[str, Any]:
    return {
        "output_language": sanitize_text_for_cover_letter_prompt(output_language),
        "search_preferences": sanitize_preferences_for_cover_letter_prompt(criteria),
        "candidate_profile": sanitize_text_for_cover_letter_prompt(profile_for_prompt),
        "job_offer": redact_offer_mapping(offer_mapping_for_prompt(offer)),
        "fit_hints": fit_hints_for_prompt(fit_hints),
    }
