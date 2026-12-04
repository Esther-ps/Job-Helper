"""Puerto de memoria auxiliar de ofertas ya puntuadas."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from job_helper.domain.offer_fit import OfferFit


@runtime_checkable
class OfferMemory(Protocol):
    """Memoria local de hechos de puntuación (sin descripción de oferta)."""

    def remember(self, fit: OfferFit) -> None: ...

    def known_ids(self) -> frozenset[str]:
        """Ids en memoria semántica; SQLite decide el skip en ``score_offers``."""
        ...
