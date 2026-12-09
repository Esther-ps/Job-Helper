"""Estado por oferta de los borradores de carta en el notebook."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class CoverLetterOfferSessionState:
    draft: str = ""
    pending: str = ""


class CoverLetterSessionStore:
    """Conserva borradores al cambiar de oferta en la misma sesión."""

    def __init__(self) -> None:
        self._by_linkedin_id: dict[str, CoverLetterOfferSessionState] = {}

    def load(self, linkedin_id: str) -> CoverLetterOfferSessionState:
        return self._by_linkedin_id.get(
            linkedin_id,
            CoverLetterOfferSessionState(),
        )

    def save(
        self,
        linkedin_id: str,
        *,
        draft: str,
        pending: str,
    ) -> None:
        self._by_linkedin_id[linkedin_id] = CoverLetterOfferSessionState(
            draft=draft,
            pending=pending,
        )
