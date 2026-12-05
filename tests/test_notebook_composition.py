"""API de notebook en composition."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from job_helper.composition import NotebookExecutionMode, build_app_for_notebook_mode


def test_build_app_for_notebook_prueba_uses_isolated_data(tmp_path: Path) -> None:
    with patch("job_helper.composition.NOTEBOOK_TEST_DATA_DIR", tmp_path / "sandbox"):
        app = build_app_for_notebook_mode(NotebookExecutionMode.PRUEBA)
    assert app.offer_source_mode.value == "file"
    assert app.data_dir == tmp_path / "sandbox"


def test_notebook_environment_html_prueba_mode_ready() -> None:
    app = build_app_for_notebook_mode(NotebookExecutionMode.PRUEBA)
    report = app.inspect_notebook_environment()
    assert report.ready
    html_out = app.notebook_environment_html()
    assert "SQLite" in html_out


def test_run_daily_selection_notebook_prueba_mode(tmp_path: Path) -> None:
    with patch("job_helper.composition.NOTEBOOK_TEST_DATA_DIR", tmp_path / "nb"):
        app = build_app_for_notebook_mode(NotebookExecutionMode.PRUEBA)
    view = app.run_daily_selection_notebook()
    assert view.error_message is None
    assert view.result is not None
    assert len(view.result.offers) <= 5
    html_out = app.notebook_selection_html(view)
    assert "jh-card" in html_out or "jh-banner" in html_out
