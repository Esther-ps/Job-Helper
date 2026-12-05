"""Datos aislados del modo prueba del notebook."""

from __future__ import annotations

import shutil
from pathlib import Path

from job_helper.application.project_root import resolve_project_path


class UnsafeNotebookSandboxError(ValueError):
    """La ruta de reinicio no es el almacén de prueba esperado."""


NOTEBOOK_TEST_DATA_REL = Path("data/notebook-prueba")


def notebook_test_data_dir(*, project_root: Path) -> Path:
    return resolve_project_path(NOTEBOOK_TEST_DATA_REL, project_root=project_root)


def reset_notebook_test_data(*, project_root: Path) -> Path:
    """Borra solo ``data/notebook-prueba`` y la recrea vacía."""
    target = notebook_test_data_dir(project_root=project_root)
    expected = resolve_project_path(NOTEBOOK_TEST_DATA_REL, project_root=project_root)
    if target != expected:
        raise UnsafeNotebookSandboxError(
            "La ruta del modo prueba no coincide con el almacén aislado esperado."
        )
    data_parent = target.parent.resolve()
    project_data = (project_root / "data").resolve()
    if data_parent != project_data:
        raise UnsafeNotebookSandboxError(
            "El almacén de prueba debe vivir bajo data/ del proyecto."
        )
    if target.is_dir():
        shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)
    return target
