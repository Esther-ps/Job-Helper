"""Control de volumen por ejecución (búsquedas, ofertas y perfiles)."""

from __future__ import annotations

from dataclasses import dataclass, field

from job_helper.domain.criteria import ExecutionLimits
from job_helper.domain.errors import domain_error


@dataclass(slots=True)
class VolumeBudget:
    limits: ExecutionLimits
    searches_used: int = field(default=0, init=False)
    offers_opened: int = field(default=0, init=False)
    profiles_visited: int = field(default=0, init=False)

    def consume_search(self) -> None:
        if self.searches_used >= self.limits.max_searches:
            raise domain_error("volume_budget.searches", "exceeded")
        self.searches_used += 1

    def consume_offer_opened(self) -> None:
        if self.offers_opened >= self.limits.max_offers_opened:
            raise domain_error("volume_budget.offers_opened", "exceeded")
        self.offers_opened += 1

    def consume_profile_visited(self) -> None:
        if self.profiles_visited >= self.limits.max_profiles_visited:
            raise domain_error("volume_budget.profiles_visited", "exceeded")
        self.profiles_visited += 1
