"""Puerto del modelo de puntuación de encaje."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.offer_fit import OfferFit


@runtime_checkable
class FitModel(Protocol):
    """Puntúa una oferta con criterios y texto de perfil.

    El adaptador devuelve texto y puntuación; ``score_offers`` asigna el
    estado definitivo según el umbral.
    """

    def score(
        self,
        offer: JobOffer,
        *,
        criteria: Criteria,
        profile_text: str,
    ) -> OfferFit: ...
