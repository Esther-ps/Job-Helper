"""Validación de URLs de ficha antes y después de navegar (adaptador LinkedIn)."""

from __future__ import annotations

import pytest

from job_helper.application.browser_session import BrowserSessionError
from job_helper.infrastructure.browser.linkedin_job_url import (
    assert_job_view_url_matches_card,
    extract_linkedin_job_view_id,
)


def test_https_linkedin_job_view_url_accepted() -> None:
    url = "https://www.linkedin.com/jobs/view/4321"
    assert extract_linkedin_job_view_id(url) == "4321"
    assert_job_view_url_matches_card(url=url, linkedin_id="4321")


@pytest.mark.parametrize(
    "url",
    [
        "http://www.linkedin.com/jobs/view/4321",
        "https://evil.example/jobs/view/4321",
        "https://www.linkedin.com/jobs/collections/4321",
        "https://www.linkedin.com/in/someone",
    ],
)
def test_rejects_unauthorized_job_urls(url: str) -> None:
    with pytest.raises(BrowserSessionError):
        extract_linkedin_job_view_id(url)


def test_rejects_id_mismatch_with_card() -> None:
    with pytest.raises(BrowserSessionError):
        assert_job_view_url_matches_card(
            url="https://www.linkedin.com/jobs/view/9999",
            linkedin_id="4321",
        )


def test_accepts_trailing_slash_and_query_after_redirect() -> None:
    url = "https://linkedin.com/jobs/view/4321/?trk=foo"
    assert extract_linkedin_job_view_id(url) == "4321"
