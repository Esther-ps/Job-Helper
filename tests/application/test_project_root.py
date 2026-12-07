"""Resolución de la raíz del proyecto."""

from __future__ import annotations

from pathlib import Path

import pytest

from job_helper.application.project_root import (
    ProjectRootNotFoundError,
    find_project_root,
    resolve_project_path,
)


def test_find_project_root_from_repo() -> None:
    root = find_project_root()
    assert (root / "pyproject.toml").is_file()


def test_resolve_project_path_relative(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text('name = "job-helper"\n', encoding="utf-8")
    nested = tmp_path / "notebooks"
    nested.mkdir()
    resolved = resolve_project_path("data/foo.sqlite", project_root=tmp_path)
    assert resolved == (tmp_path / "data/foo.sqlite").resolve()


def test_find_project_root_raises_outside_repo(tmp_path: Path) -> None:
    with pytest.raises(ProjectRootNotFoundError):
        find_project_root(start=tmp_path)
