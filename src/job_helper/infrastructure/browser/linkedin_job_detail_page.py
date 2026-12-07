"""Clasificación y extracción de fichas LinkedIn (HTML ficticio y DOM vivo)."""

from __future__ import annotations

import re

from job_helper.domain.job_detail_discard import JobDetailDiscardReason
from job_helper.infrastructure.browser.offer_page_parse import (
    extract_description_from_detail_html,
)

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

_ACCESS_RESTRICTED_MARKERS = (
    "sign in to view this job",
    "inicia sesión para ver esta oferta",
    "inicia sesion para ver esta oferta",
    "join linkedin to view",
    "únete a linkedin para ver",
    "authwall",
    "guest-job-cta",
    "join now to see job details",
)

_NO_DESCRIPTION_MARKERS = (
    "no job description",
    "sin descripción del puesto",
)

_JOB_SHELL_MARKERS = (
    "jobs-unified-top-card",
    "job-details-jobs-unified-top-card",
    "jobs-details-top-card",
    "jobs-details__main-content",
    "jobs-search__job-details",
    "jobs-description",
    "show-more-less-html",
    'id="job-details"',
)


def expected_job_id_in_url(url: str, *, linkedin_id: str) -> bool:
    match = _JOB_ID_IN_URL.search(url)
    if match is None:
        return False
    return match.group("id") == linkedin_id


def _job_shell_present(html_lower: str) -> bool:
    return any(marker in html_lower for marker in _JOB_SHELL_MARKERS)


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
    if any(marker in lowered for marker in _ACCESS_RESTRICTED_MARKERS):
        return JobDetailDiscardReason.ACCESS_RESTRICTED
    if any(marker in lowered for marker in _CONTENT_UNAVAILABLE_MARKERS):
        return JobDetailDiscardReason.CONTENT_UNAVAILABLE
    if any(marker in lowered for marker in _NO_DESCRIPTION_MARKERS):
        return JobDetailDiscardReason.NO_DESCRIPTION
    if linkedin_id not in html and not _job_shell_present(lowered):
        return JobDetailDiscardReason.NOT_FOUND
    if (
        _job_shell_present(lowered)
        and not extract_description_from_detail_html(html).strip()
    ):
        return JobDetailDiscardReason.NO_DESCRIPTION
    return JobDetailDiscardReason.EXTRACTION_FAILED
