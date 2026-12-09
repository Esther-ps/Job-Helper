"""Comprobación mínima de fotografía de CV antes del PDF."""

from __future__ import annotations

from pathlib import Path

_JPEG_MAGIC = b"\xff\xd8\xff"
_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def is_valid_cv_photo_file(path: Path) -> bool:
    if not path.is_file():
        return False
    try:
        size = path.stat().st_size
    except OSError:
        return False
    if size < 16:
        return False
    try:
        header = path.read_bytes()[:16]
    except OSError:
        return False
    return header.startswith(_JPEG_MAGIC) or header.startswith(_PNG_MAGIC)


def resolve_valid_cv_photo_path(project_root: Path) -> Path | None:
    for name in ("cv-photo.jpg", "cv-photo.png"):
        path = project_root / name
        if is_valid_cv_photo_file(path):
            return path
    return None
