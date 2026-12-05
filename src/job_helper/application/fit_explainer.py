"""Puerto del explicador opcional de encaje (no calcula la puntuación)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import JobOffer


@dataclass(frozen=True, slots=True)
class FitExplanation:
    """Texto de apoyo devuelto por el explicador; la puntuación viene del dominio."""

    explanation: str
    strengths: tuple[str, ...]
    unmet_requirements: tuple[str, ...]


@runtime_checkable
class FitExplainer(Protocol):
    """Redacta explicación y motivos.

    ``score_offers`` ignora cualquier puntuación que devuelva el modelo.
    """

    def explain(
        self,
        offer: JobOffer,
        *,
        criteria: Criteria,
        profile_text: str,
        score: int,
    ) -> FitExplanation: ...
