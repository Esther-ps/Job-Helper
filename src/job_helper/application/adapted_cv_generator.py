"""Puerto del generador opcional de currículums adaptados (no puntúa ofertas)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from job_helper.application.cover_letter_generator import CoverLetterFitHints
from job_helper.domain.adapted_cv import AdaptedCvContent
from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import JobOffer


@dataclass(frozen=True, slots=True)
class AdaptedCvText:
    """Cuerpo adaptado listo para fusionar con datos locales."""

    content: AdaptedCvContent


@dataclass(frozen=True, slots=True)
class AdaptedCvInsufficientInfo:
    """El modelo o las reglas indican que faltan datos para un CV fiable."""

    message: str


AdaptedCvGeneration = AdaptedCvText | AdaptedCvInsufficientInfo


@runtime_checkable
class AdaptedCvGenerator(Protocol):
    """Adapta el cuerpo del currículum bajo demanda."""

    def generate(
        self,
        offer: JobOffer,
        *,
        criteria: Criteria,
        profile_for_prompt: str,
        cv_body_for_prompt: str,
        section_outline: str,
        fit_hints: CoverLetterFitHints | None = None,
        output_language: str,
    ) -> AdaptedCvGeneration: ...
