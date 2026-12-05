"""Reinicio del almacén de modo prueba."""

from __future__ import annotations

from pathlib import Path

from job_helper.application.notebook_sandbox import reset_notebook_test_data


def _job_helper_root(tmp_path: Path) -> Path:
    (tmp_path / "pyproject.toml").write_text('name = "job-helper"\n', encoding="utf-8")
    return tmp_path


def test_reset_notebook_test_data_only_touches_sandbox(tmp_path: Path) -> None:
    root = _job_helper_root(tmp_path)
    real_data = root / "data"
    real_data.mkdir(parents=True)
    (real_data / "offer-scores.sqlite").write_bytes(b"real")
    sandbox = real_data / "notebook-prueba"
    sandbox.mkdir()
    (sandbox / "offer-scores.sqlite").write_bytes(b"test")

    reset_notebook_test_data(project_root=root)

    assert (real_data / "offer-scores.sqlite").read_bytes() == b"real"
    assert sandbox.is_dir()
    assert not (sandbox / "offer-scores.sqlite").exists()
