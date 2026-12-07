"""Idioma de salida de la carta a partir de la oferta (solo español o inglés)."""

from __future__ import annotations

import re
from typing import Literal

from job_helper.domain.job_offer import JobOffer

CoverLetterOutputLanguage = Literal["español", "inglés"]

_EN_HINTS = re.compile(
    r"\b(the|and|with|experience|requirements|remote|full[\s-]?time|job|role)\b",
    re.IGNORECASE,
)


def cover_letter_output_language(
    offer: JobOffer,
    *,
    accepted_languages: tuple[str, ...] = (),
) -> CoverLetterOutputLanguage:
    del accepted_languages
    sample = f"{offer.title}\n{offer.description}"[:4_000]
    if _EN_HINTS.search(sample) and not _looks_spanish(sample):
        return "inglés"
    return "español"


def _looks_spanish(text: str) -> bool:
    lowered = text.lower()
    hits = sum(
        1
        for token in (
            " experiencia ",
            " requisitos ",
            " remoto ",
            " empresa ",
            " candidatura ",
            " años ",
        )
        if token in lowered
    )
    return hits >= 2
