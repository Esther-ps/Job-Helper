"""Puerto del generador opcional de cartas de presentación (no puntúa ofertas)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import JobOffer


@dataclass(frozen=True, slots=True)
class CoverLetterFitHints:
    """Apoyo del encaje ya calculado; no es fuente de verdad sobre competencias."""

    explanation: str
    strengths: tuple[str, ...]
    unmet_requirements: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CoverLetterText:
    """Carta validada lista para mostrar al usuario."""

    markdown: str


@dataclass(frozen=True, slots=True)
class CoverLetterInsufficientInfo:
    """El modelo o las reglas indican que faltan datos para una carta fiable."""

    message: str


CoverLetterGeneration = CoverLetterText | CoverLetterInsufficientInfo


@runtime_checkable
class CoverLetterGenerator(Protocol):
    """Redacta una carta de presentación bajo demanda."""

    def generate(
        self,
        offer: JobOffer,
        *,
        criteria: Criteria,
        profile_for_prompt: str,
        fit_hints: CoverLetterFitHints | None = None,
        template_reference: str,
        output_language: str,
    ) -> CoverLetterGeneration: ...
