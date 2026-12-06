"""Clasificación y extracción de fichas LinkedIn (HTML ficticio y DOM vivo)."""

from __future__ import annotations

import re

from job_helper.domain.job_detail_discard import JobDetailDiscardReason

_JOB_ID_IN_URL = re.compile(r"/jobs/view/(?P<id>[0-9]+)", re.IGNORECASE)

_CONTENT_UNAVAILABLE_MARKERS = (
    "ya no está aceptando solicitudes",
    "no longer accepting applications",
    "this job is no longer available",
    "esta oferta de empleo ya no está disponible",
    "job posting has been removed",
    "oferta de empleo ha sido eliminada",
    "page not found",
    "página no encontrada",
)

_NO_DESCRIPTION_MARKERS = (
    "no job description",
    "sin descripción del puesto",
)

_JOB_SHELL_MARKERS = (
    "jobs-unified-top-card",
    "job-details-jobs-unified-top-card",
    "jobs-details-top-card",
    "jobs-description",
    "show-more-less-html",
)


def expected_job_id_in_url(url: str, *, linkedin_id: str) -> bool:
    match = _JOB_ID_IN_URL.search(url)
    if match is None:
        return False
    return match.group("id") == linkedin_id


def classify_empty_job_detail(
    html: str,
    *,
    url: str,
    linkedin_id: str,
) -> JobDetailDiscardReason:
    """Inferir el motivo cuando no hay descripción extraíble."""
    lowered = html.lower()
    if not expected_job_id_in_url(url, linkedin_id=linkedin_id):
        return JobDetailDiscardReason.NAVIGATION_MISMATCH
    if any(marker in lowered for marker in _CONTENT_UNAVAILABLE_MARKERS):
        return JobDetailDiscardReason.CONTENT_UNAVAILABLE
    if any(marker in lowered for marker in _NO_DESCRIPTION_MARKERS):
        return JobDetailDiscardReason.NO_DESCRIPTION
    if linkedin_id not in html and not any(m in lowered for m in _JOB_SHELL_MARKERS):
        return JobDetailDiscardReason.NOT_FOUND
    return JobDetailDiscardReason.EXTRACTION_FAILED
