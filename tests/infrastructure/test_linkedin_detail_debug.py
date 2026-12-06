"""Volcado local de HTML de fichas."""

from __future__ import annotations

from job_helper.infrastructure.browser.linkedin_detail_debug import (
    save_job_detail_html,
)


def test_save_job_detail_html_writes_under_data_root(tmp_path) -> None:
    path = save_job_detail_html(
        linkedin_id="12345",
        html="<html>sample</html>",
        data_root=tmp_path,
    )
    assert path is not None
    assert path.read_text(encoding="utf-8") == "<html>sample</html>"
    assert path.name == "12345.html"