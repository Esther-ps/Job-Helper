"""Localización de la raíz del proyecto independiente del directorio de trabajo."""

from __future__ import annotations

from pathlib import Path


class ProjectRootNotFoundError(FileNotFoundError):
    """No se encontró la raíz del repositorio job-helper."""


def find_project_root(*, start: Path | None = None) -> Path:
    """Sube desde ``start`` (o el cwd) hasta hallar ``pyproject.toml`` de job-helper."""
    current = (start or Path.cwd()).resolve()
    for directory in (current, *current.parents):
        marker = directory / "pyproject.toml"
        if not marker.is_file():
            continue
        text = marker.read_text(encoding="utf-8")
        if 'name = "job-helper"' in text:
            return directory
    msg = (
        "No se encontró la raíz de Job-Helper (pyproject.toml). "
        "Ejecuta el notebook desde el repositorio o abre Jupyter en su raíz."
    )
    raise ProjectRootNotFoundError(msg)


def resolve_project_path(path: Path | str, *, project_root: Path) -> Path:
    """Resuelve una ruta relativa frente a la raíz del proyecto."""
    candidate = Path(path)
    if candidate.is_absolute():
        return candidate.resolve()
    return (project_root / candidate).resolve()
