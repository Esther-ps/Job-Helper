"""Serialización de ofertas para re-puntuar sin volver a abrir LinkedIn."""

from __future__ import annotations

import json

from job_helper.domain.job_offer import JobOffer
from job_helper.domain.work_modality_inference import enrich_offer_modality


def snapshot_job_offer(offer: JobOffer) -> str:
    """JSON compacto con los campos que intervienen en la puntuación."""
    return json.dumps(offer.model_dump(mode="json"), ensure_ascii=False, sort_keys=True)


def job_offer_from_snapshot(
    raw: str,
    *,
    linkedin_id: str,
) -> JobOffer | None:
    if not raw.strip():
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    data = {**data, "linkedin_id": linkedin_id}
    try:
        offer = JobOffer.model_validate(data)
    except ValueError:
        return None
    modality = enrich_offer_modality(
        modality=offer.modality,
        title=offer.title,
        description=offer.description,
    )
    if modality is offer.modality:
        return offer
    return offer.model_copy(update={"modality": modality})
