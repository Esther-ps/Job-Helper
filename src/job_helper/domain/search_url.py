"""URL de búsqueda de empleo en LinkedIn (función pura)."""

from __future__ import annotations

from urllib.parse import quote, urlencode

from job_helper.domain.criteria import SearchCriteria
from job_helper.domain.job_offer import WorkModality

LINKEDIN_JOBS_SEARCH_BASE = "https://www.linkedin.com/jobs/search/"

_MODALITY_FILTER: dict[WorkModality, str] = {
    WorkModality.ONSITE: "1",
    WorkModality.REMOTE: "2",
    WorkModality.HYBRID: "3",
}


def build_linkedin_search_url(search: SearchCriteria) -> str:
    """Construye la URL de listado de LinkedIn a partir de un SearchCriteria."""
    params: list[tuple[str, str]] = []
    if search.roles:
        params.append(("keywords", " ".join(search.roles)))
    if search.locations:
        params.append(("location", ", ".join(search.locations)))

    modality_codes = [
        code
        for modality in search.modalities
        if (code := _MODALITY_FILTER.get(modality)) is not None
    ]
    if modality_codes:
        params.append(("f_WT", ",".join(modality_codes)))

    if search.posted_within:
        key, sep, value = search.posted_within.partition("=")
        if sep:
            params.append((key, value))
        else:
            params.append(("f_TPR", search.posted_within))

    query = urlencode(params, quote_via=quote)
    return f"{LINKEDIN_JOBS_SEARCH_BASE}?{query}"
