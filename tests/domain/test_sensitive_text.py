"""Redacción y detección de texto sensible."""

from __future__ import annotations

from job_helper.domain.sensitive_text import (
    contains_forbidden_sensitive_text,
    redact_contact_text,
    text_reproduces_source,
)


def test_redact_contact_text_removes_email_and_spanish_mobile() -> None:
    raw = "Escribe a ana@ejemplo.es o llama al 612345678."
    redacted = redact_contact_text(raw)
    assert "ana@ejemplo.es" not in redacted
    assert "612345678" not in redacted
    assert "[redactado]" in redacted


def test_contains_forbidden_detects_spanish_nine_digit_phone() -> None:
    assert contains_forbidden_sensitive_text("Tel: 698765432")


def test_text_reproduces_source_detects_long_description_copy() -> None:
    description = (
        "Descripción larga de la oferta con stack Python y APIs REST "
        "para backend en producto digital."
    )
    copy = f"Resumen: {description}"
    assert text_reproduces_source(copy, description)
