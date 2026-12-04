"""Control de volumen por ejecución (búsquedas, ofertas y perfiles)."""

from __future__ import annotations

from job_helper.domain.criteria import ExecutionLimits
from job_helper.domain.model import DomainModel
from job_helper.shared.errors import domain_error


class VolumeBudget(DomainModel):
    limits: ExecutionLimits
    searches_used: int = 0
    offers_opened: int = 0
    profiles_visited: int = 0

    def ensure_search_available(self) -> None:
        """Comprueba cupo de búsquedas sin consumirlo (antes de navegar)."""
        if self.searches_used >= self.limits.max_searches:
            raise domain_error("volume_budget.searches", "exceeded")

    def ensure_offer_available(self) -> None:
        """Comprueba cupo de aperturas sin consumirlo (antes de navegar)."""
        if self.offers_opened >= self.limits.max_offers_opened:
            raise domain_error("volume_budget.offers_opened", "exceeded")

    def consume_search(self) -> VolumeBudget:
        self.ensure_search_available()
        return self.model_copy(update={"searches_used": self.searches_used + 1})

    def consume_offer_opened(self) -> VolumeBudget:
        self.ensure_offer_available()
        return self.model_copy(update={"offers_opened": self.offers_opened + 1})

    def consume_profile_visited(self) -> VolumeBudget:
        if self.profiles_visited >= self.limits.max_profiles_visited:
            raise domain_error("volume_budget.profiles_visited", "exceeded")
        return self.model_copy(update={"profiles_visited": self.profiles_visited + 1})
