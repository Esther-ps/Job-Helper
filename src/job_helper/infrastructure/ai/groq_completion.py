"""Extracción segura del contenido de completions Groq."""

from __future__ import annotations

from typing import Any


def groq_completion_message_content(completion: Any) -> str:
    choices = getattr(completion, "choices", None)
    if not choices:
        msg = "El modelo no devolvió una respuesta utilizable."
        raise ValueError(msg)
    first = choices[0]
    message = getattr(first, "message", None)
    if message is None:
        msg = "El modelo no devolvió una respuesta utilizable."
        raise ValueError(msg)
    content = getattr(message, "content", None)
    if content is None:
        msg = "El modelo no devolvió contenido."
        raise ValueError(msg)
    text = str(content).strip()
    if not text:
        msg = "El modelo no devolvió contenido."
        raise ValueError(msg)
    return text
