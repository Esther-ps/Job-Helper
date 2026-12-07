"""Volcado local de HTML de fichas."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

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
    assert path == tmp_path / "debug" / "linkedin-detail" / "12345.html"
    assert path.read_text(encoding="utf-8") == "<html>sample</html>"
    assert path.name == "12345.html"


def test_save_job_detail_html_requires_explicit_data_root() -> None:
    with pytest.raises(TypeError):
        save_job_detail_html(linkedin_id="1", html="<p/>")  # type: ignore[call-arg]


def test_debug_html_paths_are_gitignored() -> None:
    project_root = Path(__file__).resolve().parents[2]
    samples = (
        project_root / "data" / "debug" / "linkedin-detail" / "sample.html",
        project_root
        / "notebooks"
        / "data"
        / "debug"
        / "linkedin-detail"
        / "sample.html",
    )
    for sample in samples:
        result = subprocess.run(
            ["git", "check-ignore", "-q", str(sample)],
            cwd=project_root,
            check=False,
        )
        assert result.returncode == 0, f"expected gitignored: {sample}"
