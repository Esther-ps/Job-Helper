"""Copia al portapapeles del sistema (Windows)."""

from __future__ import annotations

import subprocess
import sys


def copy_text_to_system_clipboard(text: str) -> bool:
    """Copia texto; en Windows usa ``clip`` con UTF-16LE."""
    if not text.strip():
        return False
    if sys.platform != "win32":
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
