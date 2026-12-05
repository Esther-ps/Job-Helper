"""Datos aislados del modo prueba del notebook."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from job_helper.application.project_root import resolve_project_path
from job_helper.application.run_lock import RunLockError


class UnsafeNotebookSandboxError(ValueError):
    """La ruta de reinicio no es el almacén de prueba esperado."""


class NotebookSandboxBusyError(RunLockError):
    """Hay una ejecución usando el almacén de prueba."""


NOTEBOOK_TEST_DATA_REL = Path("data/notebook-prueba")


def notebook_test_data_dir(*, project_root: Path) -> Path:
    return resolve_project_path(NOTEBOOK_TEST_DATA_REL, project_root=project_root)


def validate_notebook_sandbox_target(*, target: Path, project_root: Path) -> None:
    """Comprueba que ``target`` es el directorio de prueba real, sin redirecciones."""
    resolved_root = project_root.resolve()
    expected = (resolved_root / NOTEBOOK_TEST_DATA_REL).resolve()
    resolved_target = target.resolve()
    if resolved_target != expected:
        raise UnsafeNotebookSandboxError(
            "La ruta del modo prueba no coincide con el almacén aislado esperado."
        )
    data_dir = (resolved_root / "data").resolve()
    if resolved_target.parent != data_dir:
        raise UnsafeNotebookSandboxError(
            "El almacén de prueba debe vivir bajo data/ del proyecto."
        )
    _reject_symlinks_on_path(target, stop_at=resolved_root)


def _reject_symlinks_on_path(path: Path, *, stop_at: Path) -> None:
    current = path
    while True:
        if current.is_symlink():
            raise UnsafeNotebookSandboxError(
                "Se detectó un enlace simbólico en la ruta del almacén de prueba."
            )
        if current.resolve() == stop_at.resolve():
            break
        if current.parent == current:
            break
        current = current.parent
    if path.exists() and not path.is_dir():
        raise UnsafeNotebookSandboxError("El almacén de prueba debe ser un directorio.")


def clear_notebook_sandbox_directory(target: Path) -> Path:
    """Borra y recrea el directorio de prueba ya validado."""
    if target.is_dir():
        shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        os.chmod(target, 0o755)
    return target


def reset_notebook_test_data(*, project_root: Path) -> Path:
    """Valida la ruta y borra solo ``data/notebook-prueba``."""
    target = notebook_test_data_dir(project_root=project_root)
    validate_notebook_sandbox_target(target=target, project_root=project_root)
    return clear_notebook_sandbox_directory(target)
