"""Datos aislados del modo prueba del notebook."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from job_helper.application.project_root import resolve_project_path
from job_helper.application.run_lock import RunLockError

_RUN_LOCK_NAME = "run.lock"


class UnsafeNotebookSandboxError(ValueError):
    """La ruta de reinicio no es el almacén de prueba esperado."""


class NotebookSandboxBusyError(RunLockError):
    """Hay una ejecución usando el almacén de prueba."""


NOTEBOOK_TEST_DATA_REL = Path("data/notebook-prueba")


def notebook_test_data_dir(*, project_root: Path) -> Path:
    return resolve_project_path(NOTEBOOK_TEST_DATA_REL, project_root=project_root)


def is_notebook_prueba_data_dir(data_dir: Path, *, project_root: Path) -> bool:
    """True si ``data_dir`` es el almacén aislado del modo prueba."""
    expected = notebook_test_data_dir(project_root=project_root).resolve()
    return data_dir.resolve() == expected


def validate_notebook_sandbox_target(*, target: Path, project_root: Path) -> None:
    """Comprueba la ruta del almacén sin seguir redirecciones peligrosas."""
    root = project_root.absolute()
    expected = root / NOTEBOOK_TEST_DATA_REL
    actual = target.absolute()
    if actual != expected:
        raise UnsafeNotebookSandboxError(
            "La ruta del modo prueba no coincide con el almacén aislado esperado."
        )
    data_dir = root / "data"
    if actual.parent != data_dir:
        raise UnsafeNotebookSandboxError(
            "El almacén de prueba debe vivir bajo data/ del proyecto."
        )
    _reject_reparse_points(expected)
    if expected.exists():
        resolved = expected.resolve()
        try:
            resolved.relative_to(data_dir.resolve())
        except ValueError as exc:
            raise UnsafeNotebookSandboxError(
                "El almacén de prueba resuelto queda fuera de data/ del proyecto."
            ) from exc


def _path_is_reparse_point(path: Path) -> bool:
    if path.is_symlink():
        return True
    if hasattr(path, "is_junction") and path.is_junction():
        return True
    return False


def _reject_reparse_points(path: Path) -> None:
    current = path
    while True:
        if _path_is_reparse_point(current):
            raise UnsafeNotebookSandboxError(
                "Se detectó un enlace o junction en la ruta del almacén de prueba."
            )
        if current.parent == current:
            break
        current = current.parent
    if path.exists():
        if _path_is_reparse_point(path):
            raise UnsafeNotebookSandboxError(
                "Se detectó un enlace o junction en la ruta del almacén de prueba."
            )
        if not path.is_dir():
            raise UnsafeNotebookSandboxError(
                "El almacén de prueba debe ser un directorio."
            )


def _is_active_lock_file(child: Path, lock_path: Path) -> bool:
    try:
        return child.samefile(lock_path)
    except OSError:
        return child.name == _RUN_LOCK_NAME and child.parent == lock_path.parent


def clear_notebook_sandbox_directory(
    target: Path,
    *,
    preserve_lock: Path | None = None,
) -> Path:
    """Borra el contenido del almacén de prueba; opcionalmente conserva run.lock."""
    target.mkdir(parents=True, exist_ok=True)
    if not target.is_dir():
        raise UnsafeNotebookSandboxError("El almacén de prueba debe ser un directorio.")
    for child in list(target.iterdir()):
        if preserve_lock is not None and _is_active_lock_file(child, preserve_lock):
            continue
        if child.is_dir() and not _path_is_reparse_point(child):
            shutil.rmtree(child)
        elif child.is_dir():
            shutil.rmtree(child)
        else:
            try:
                child.unlink()
            except OSError:
                if preserve_lock is not None and _is_active_lock_file(
                    child, preserve_lock
                ):
                    continue
                raise
    if os.name == "nt":
        os.chmod(target, 0o755)
    return target


def reset_notebook_test_data(*, project_root: Path) -> Path:
    """Valida la ruta y borra solo ``data/notebook-prueba``."""
    target = notebook_test_data_dir(project_root=project_root)
    validate_notebook_sandbox_target(target=target, project_root=project_root)
    return clear_notebook_sandbox_directory(target)
