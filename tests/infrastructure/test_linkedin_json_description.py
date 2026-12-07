"""Extracción de descripción desde JSON embebido en HTML."""

from __future__ import annotations

from pathlib import Path

from job_helper.infrastructure.browser.linkedin_json_description import (
    description_from_html_script_blobs,
    description_from_json_tree,
)
from job_helper.infrastructure.browser.linkedin_live_parse import (
    extract_live_job_description,
)

_FIXTURES = (
    Path(__file__).resolve().parents[1] / "fixtures" / "linkedin" / "live-detail"
)


def test_description_from_json_tree_nested_text() -> None:
    payload = {
        "included": [
            {
                "$type": "com.linkedin.voyager.jobs.JobPosting",
                "description": {"text": "a" * 50},
            }
        ]
    }
    text = description_from_json_tree(payload)
    assert len(text) >= 50


def test_description_from_html_code_blob_fixture() -> None:
    html = (_FIXTURES / "code-script-json.html").read_text(encoding="utf-8")
    text = description_from_html_script_blobs(html)
    assert "Python" in text
    assert extract_live_job_description(html) == text
