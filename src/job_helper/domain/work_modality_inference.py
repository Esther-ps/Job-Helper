"""Inferencia conservadora de modalidad solo desde texto autorizado."""

from __future__ import annotations

from job_helper.domain.job_offer import WorkModality
from job_helper.domain.text_matching import contains_whole_phrase


def infer_work_modality_from_text(*parts: str) -> WorkModality:
    """Devuelve ``UNKNOWN`` si el texto no indica modalidad de forma explícita."""
    blob = "\n".join(part for part in parts if part.strip())
    if not blob.strip():
        return WorkModality.UNKNOWN
    remote_markers = (
        "teletrabajo",
        "trabajo remoto",
        "remoto",
        "remote",
        "work from home",
        "desde casa",
    )
    hybrid_markers = ("híbrido", "hibrido", "hybrid")
    onsite_markers = ("presencial", "onsite", "on-site", "en oficina")
    if any(contains_whole_phrase(blob, marker) for marker in hybrid_markers):
        return WorkModality.HYBRID
    if any(contains_whole_phrase(blob, marker) for marker in remote_markers):
        return WorkModality.REMOTE
    if any(contains_whole_phrase(blob, marker) for marker in onsite_markers):
        return WorkModality.ONSITE
    return WorkModality.UNKNOWN


def enrich_offer_modality(
    *,
    modality: WorkModality,
    title: str,
    description: str,
) -> WorkModality:
    if modality is not WorkModality.UNKNOWN:
        return modality
    return infer_work_modality_from_text(title, description)
