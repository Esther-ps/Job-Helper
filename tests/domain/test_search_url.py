"""URL de búsqueda LinkedIn."""

from urllib.parse import parse_qs, urlparse

from job_helper.domain.criteria import SearchCriteria
from job_helper.domain.job_offer import WorkModality
from job_helper.domain.search_url import (
    LINKEDIN_JOBS_SEARCH_BASE,
    build_linkedin_search_url,
)


def test_build_linkedin_search_url_matches_example_criteria() -> None:
    search = SearchCriteria(
        roles=("desarrollador backend",),
        locations=("Madrid",),
        modalities=(WorkModality.REMOTE, WorkModality.HYBRID),
        posted_within="f_TPR=r86400",
    )
    url = build_linkedin_search_url(search)
    parsed = urlparse(url)
    assert parsed.scheme == "https"
    assert parsed.netloc == "www.linkedin.com"
    assert parsed.path == "/jobs/search/"
    query = parse_qs(parsed.query)
    assert query["keywords"] == ["desarrollador backend"]
    assert query["location"] == ["Madrid"]
    assert query["f_WT"] == ["2,3"]
    assert query["f_TPR"] == ["r86400"]


def test_build_linkedin_search_url_joins_multiple_roles_and_locations() -> None:
    search = SearchCriteria(
        roles=("python", "backend"),
        locations=("Madrid", "Barcelona"),
        modalities=(WorkModality.REMOTE,),
        posted_within="f_TPR=r604800",
    )
    url = build_linkedin_search_url(search)
    query = parse_qs(urlparse(url).query)
    assert query["keywords"] == ["python backend"]
    assert query["location"] == ["Madrid, Barcelona"]
    assert query["f_WT"] == ["2"]
    assert query["f_TPR"] == ["r604800"]


def test_build_linkedin_search_url_omits_modality_filter_when_unknown_only() -> None:
    search = SearchCriteria(
        roles=("dev",),
        locations=("Remoto",),
        modalities=(WorkModality.UNKNOWN,),
        posted_within="f_TPR=r86400",
    )
    url = build_linkedin_search_url(search)
    query = parse_qs(urlparse(url).query)
    assert "f_WT" not in query


def test_build_linkedin_search_url_starts_from_stable_base() -> None:
    search = SearchCriteria(
        roles=("a",),
        locations=("b",),
        modalities=(WorkModality.ONSITE,),
        posted_within="f_TPR=r86400",
    )
    url = build_linkedin_search_url(search)
    assert url.startswith(LINKEDIN_JOBS_SEARCH_BASE)
    query = parse_qs(urlparse(url).query)
    assert query["f_WT"] == ["1"]
