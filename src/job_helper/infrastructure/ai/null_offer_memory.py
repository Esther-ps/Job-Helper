"""Implementación nula del puerto OfferMemory (sin Mem0)."""

from __future__ import annotations

from job_helper.domain.offer_fit import OfferFit


class NullOfferMemory:
    """Memoria auxiliar desactivada: SQLite sigue siendo el estado operativo."""

    def remember(self, fit: OfferFit) -> None:
        del fit

    def known_ids(self) -> frozenset[str]:
        return frozenset()
