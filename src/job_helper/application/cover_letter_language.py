"""Idioma de salida de la carta a partir de la oferta y los criterios."""

from __future__ import annotations

import re

from job_helper.domain.job_offer import JobOffer

_EN_HINTS = re.compile(
    r"\b(the|and|with|experience|requirements|remote|full[\s-]?time|job|role)\b",
    re.IGNORECASE,
)


def cover_letter_output_language(
    offer: JobOffer,
    *,
    accepted_languages: tuple[str, ...],
) -> str:
    sample = f"{offer.title}\n{offer.description}"[:4_000]
    if _EN_HINTS.search(sample) and not _looks_spanish(sample):
        return "inglés"
    for language in accepted_languages:
        normalized = language.strip().lower()
        if normalized:
            return language.strip()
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
