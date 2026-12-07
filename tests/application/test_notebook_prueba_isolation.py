"""Aislamiento del modo prueba y recuperación de shortlist sin re-puntuar."""

from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path

from job_helper.application.notebook_sandbox import is_notebook_prueba_data_dir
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
        "# Perfil\n\nPython\n",
        encoding="utf-8",
    )
    return tmp_path


def test_prueba_data_dir_is_isolated_from_habitual(tmp_path: Path) -> None:
    root = _write_job_helper_root(tmp_path)
    prueba = build_app_for_notebook_mode(
        NotebookExecutionMode.PRUEBA,
        project_root=root,
    )
    habitual = build_app_for_notebook_mode(
        NotebookExecutionMode.HABITUAL,
        project_root=root,
    )
    assert is_notebook_prueba_data_dir(prueba.data_dir, project_root=root)
    assert not is_notebook_prueba_data_dir(habitual.data_dir, project_root=root)
    assert prueba.data_dir != habitual.data_dir


def test_prueba_run_does_not_touch_habitual_sqlite(tmp_path: Path) -> None:
    root = _write_job_helper_root(tmp_path)
    habitual_db = root / "data" / "offer-scores.sqlite"
    habitual_db.parent.mkdir(parents=True, exist_ok=True)
    habitual_db.write_bytes(b"HABITUAL_MARKER")

    app = build_app_for_notebook_mode(
        NotebookExecutionMode.PRUEBA,
        project_root=root,
    )
    view = app.run_daily_selection_notebook()
    assert view.error_message is None
    assert habitual_db.read_bytes() == b"HABITUAL_MARKER"
    prueba_db = app.data_dir / "offer-scores.sqlite"
    assert prueba_db.is_file()
    assert prueba_db != habitual_db


def test_prueba_second_run_shows_recovered_shortlist(tmp_path: Path) -> None:
    root = _write_job_helper_root(tmp_path)
    app = build_app_for_notebook_mode(
        NotebookExecutionMode.PRUEBA,
        project_root=root,
    )
    first = app.run_daily_selection_notebook()
    assert first.error_message is None
    assert first.result is not None
    if not first.result.has_offers:
        return

    second = app.run_daily_selection_notebook()
    assert second.error_message is None
    assert second.result is not None
    assert second.recovered_from_history is True
    assert len(second.result.offers) == 0
    assert len(second.historical_offers) == len(first.result.offers)
    html_out = app.notebook_selection_html(second)
    assert "historial" in html_out.lower()
    assert "jh-card" in html_out

    db = app.data_dir / "offer-scores.sqlite"
    with sqlite3.connect(db) as conn:
        scored = conn.execute(
            "SELECT COUNT(*) FROM offer_scores WHERE status IN ('seen', 'discarded')"
        ).fetchone()[0]
    assert scored >= len(first.result.offers)
