"""Clasificación de fichas LinkedIn sin descripción extraíble."""

from __future__ import annotations

from pathlib import Path

from job_helper.domain.job_detail_discard import JobDetailDiscardReason
from job_helper.infrastructure.browser.linkedin_job_detail_page import (
    classify_empty_job_detail,
)

_FIXTURES = (
    Path(__file__).resolve().parents[1] / "fixtures" / "linkedin" / "live-detail"
)


def test_classify_unavailable_job_posting() -> None:
    html = (_FIXTURES / "unavailable.html").read_text(encoding="utf-8")
    reason = classify_empty_job_detail(
        html,
        url="https://www.linkedin.com/jobs/view/123",
        linkedin_id="123",
    )
    assert reason is JobDetailDiscardReason.CONTENT_UNAVAILABLE


def test_classify_no_description_when_shell_is_empty() -> None:
    html = (_FIXTURES / "empty-markup-shell.html").read_text(encoding="utf-8")
    reason = classify_empty_job_detail(
        html,
        url="https://www.linkedin.com/jobs/view/8000",
        linkedin_id="8000",
    )
    assert reason is JobDetailDiscardReason.NO_DESCRIPTION


def test_classify_access_restricted_authwall() -> None:
    html = (_FIXTURES / "authwall-job.html").read_text(encoding="utf-8")
    reason = classify_empty_job_detail(
        html,
        url="https://www.linkedin.com/jobs/view/9000",
        linkedin_id="9000",
    )
    assert reason is JobDetailDiscardReason.ACCESS_RESTRICTED
