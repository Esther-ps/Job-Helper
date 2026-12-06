"""Ids que la recogida debe omitir según el historial SQLite."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CollectionSkipPlan:
    """Ofertas ya puntuadas o excluidas por criterios (no reabrir)."""

    scored: frozenset[str]
    excluded: frozenset[str]

    def all_ids(self) -> frozenset[str]:
        return self.scored | self.excluded
