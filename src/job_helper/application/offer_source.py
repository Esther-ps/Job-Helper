"""Puerto de obtención de ofertas (listado de tarjetas y apertura de ficha)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from job_helper.domain.criteria import Criteria, SearchCriteria
from job_helper.domain.job_offer import JobOffer


@runtime_checkable
class OfferSource(Protocol):
    """Fuente de ofertas: tarjetas parciales y enriquecimiento en ficha."""

    def list_cards(self, search: SearchCriteria) -> tuple[JobOffer, ...]:
        """Devuelve tarjetas de una búsqueda (p. ej. descripción vacía)."""

    def open_card(self, card: JobOffer, *, criteria: Criteria) -> JobOffer:
        """Abre la ficha de una tarjeta y devuelve el JobOffer enriquecido."""
