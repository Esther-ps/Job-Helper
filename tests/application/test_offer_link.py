"""Enlaces seguros de ofertas."""

from __future__ import annotations

from job_helper.application.offer_link import safe_offer_href


def test_safe_offer_href_allows_https_linkedin() -> None:
    url = "https://www.linkedin.com/jobs/view/123"
    assert safe_offer_href(url) == url


def test_safe_offer_href_rejects_http() -> None:
    assert safe_offer_href("http://www.linkedin.com/jobs/view/1") is None


def test_safe_offer_href_rejects_unknown_host() -> None:
    assert safe_offer_href("https://evil.example.org/job") is None


def test_safe_offer_href_allows_fixture_example() -> None:
    url = "https://example.com/job"
    assert safe_offer_href(url) == url
