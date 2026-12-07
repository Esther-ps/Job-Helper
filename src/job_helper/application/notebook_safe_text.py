"""Texto seguro para widgets HTML del notebook."""

from __future__ import annotations

import html
import re

from job_helper.domain.sensitive_text import strip_control_characters

_TAG_PATTERN = re.compile(r"<[^>]+>")


def safe_notebook_message(text: str) -> str:
    """Escapa HTML y elimina etiquetas del mensaje mostrado al usuario."""
    cleaned = strip_control_characters(text)
    without_tags = _TAG_PATTERN.sub("", cleaned)
    return html.escape(without_tags)


def safe_notebook_html_paragraph(message: str, *, error: bool = False) -> str:
    css = "color:#dc2626" if error else "color:#166534"
    return f"<p style='{css}'>{safe_notebook_message(message)}</p>"
