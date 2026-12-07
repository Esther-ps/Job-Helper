"""Copia al portapapeles del sistema (Windows fuera de contenedores)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def system_clipboard_available() -> bool:
    """Portapapeles automático solo en Windows nativo (no Docker)."""
    if sys.platform != "win32":
        return False
    if Path("/.dockerenv").is_file():
        return False
    return True


def copy_text_to_system_clipboard(text: str) -> bool:
    """Copia texto; en Windows usa ``clip`` con UTF-16LE."""
    if not text.strip():
        return False
    if not system_clipboard_available():
        return False
    try:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.run(
            ["clip"],
            input=text.encode("utf-16le"),
            check=True,
            creationflags=flags,
        )
        return True
    except (OSError, subprocess.CalledProcessError):
        return False
