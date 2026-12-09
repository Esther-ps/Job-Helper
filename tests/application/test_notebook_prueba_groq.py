"""Groq opcional en modo prueba del notebook (sin llamadas en CI)."""

from __future__ import annotations

import shutil
from pathlib import Path
from unittest.mock import MagicMock, patch

from job_helper.application.notebook_environment import ComponentHealth
from job_helper.composition import NotebookExecutionMode, build_app_for_notebook_mode

_REPO = Path(__file__).resolve().parents[2]


def _write_job_helper_root(tmp_path: Path) -> Path:
    (tmp_path / "pyproject.toml").write_text('name = "job-helper"\n', encoding="utf-8")
    shutil.copytree(
        _REPO / "tests/fixtures/linkedin",
        tmp_path / "tests/fixtures/linkedin",
    )
    criteria = tmp_path / "tests/fixtures/criteria-backend-madrid.yaml"
    criteria.parent.mkdir(parents=True, exist_ok=True)
    criteria.write_text(
        (_REPO / "tests/fixtures/criteria-backend-madrid.yaml").read_text(
            encoding="utf-8"
        ),
        encoding="utf-8",
    )
    (tmp_path / "profile.example.md").write_text(
        "# Perfil\n\n## Stack\n\n- Python\n",
        encoding="utf-8",
    )
    return tmp_path


def test_prueba_groq_off_skips_fit_explainer(tmp_path: Path) -> None:
    root = _write_job_helper_root(tmp_path)
    app = build_app_for_notebook_mode(
        NotebookExecutionMode.PRUEBA,
        project_root=root,
        prueba_groq_enabled=False,
    )
    explainer = MagicMock()
    with patch("job_helper.composition.open_fit_explainer", return_value=explainer):
        app.run_daily_selection()
    explainer.assert_not_called()


def test_prueba_groq_on_calls_fit_explainer(tmp_path: Path) -> None:
    root = _write_job_helper_root(tmp_path)
    app = build_app_for_notebook_mode(
        NotebookExecutionMode.PRUEBA,
        project_root=root,
        prueba_groq_enabled=True,
    )
    with patch("job_helper.composition.open_fit_explainer") as open_fn:
        open_fn.return_value = None
        app.run_daily_selection()
    open_fn.assert_called_once()


def test_environment_reports_prueba_groq_off() -> None:
    app = build_app_for_notebook_mode(
        NotebookExecutionMode.PRUEBA,
        prueba_groq_enabled=False,
    )
    groq = next(
        c for c in app.inspect_notebook_environment().components if "Groq" in c.name
    )
    assert groq.health is ComponentHealth.OPTIONAL_OFF
    assert "desactivado" in groq.detail.lower()


def test_open_cover_letter_none_when_prueba_groq_off() -> None:
    app = build_app_for_notebook_mode(
        NotebookExecutionMode.PRUEBA,
        prueba_groq_enabled=False,
    )
    with patch.dict(
        "os.environ", {"GROQ_API_KEY": "k", "GROQ_MODEL": "m"}, clear=False
    ):
        assert app.open_cover_letter_generator() is None
