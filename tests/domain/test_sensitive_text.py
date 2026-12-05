"""Redacción y detección de texto sensible."""

from __future__ import annotations

import pytest

from job_helper.application.fit_explainer import FitExplanation
from job_helper.application.fit_explanation_sanitizer import sanitize_fit_explanation
from job_helper.domain.sensitive_text import (
    contains_forbidden_sensitive_text,
    redact_contact_text,
    redact_offer_mapping,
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


def test_salary_and_year_ranges_are_not_treated_as_phones() -> None:
    salary_range = "Salario 36.000 - 50.000 EUR brutos anuales."
    year_range = "Experiencia entre 2024 - 2025 en el sector."
    compact_salary = "Rango 1.200 - 1.500 €/mes."

    for text in (salary_range, year_range, compact_salary):
        assert not contains_forbidden_sensitive_text(text)
        redacted = redact_contact_text(text)
        assert "36.000" in redacted or "2024" in redacted or "1.200" in redacted
        assert "[redactado]" not in redacted


def test_redact_preserves_salary_in_offer_mapping_for_groq() -> None:
    offer = {
        "title": "Backend",
        "description": "Stack Python. Paquete 36.000 - 50.000 €.",
        "company": "Acme",
    }
    redacted = redact_offer_mapping(offer)
    assert "36.000 - 50.000" in redacted["description"]


@pytest.mark.parametrize(
    "phone",
    [
        "+34 612 345 678",
        "(34) 612-345-678",
        "+34-612-34-56-78",
    ],
)
def test_redact_and_detect_real_phones_in_various_formats(phone: str) -> None:
    text = f"Contacto: {phone} en horario laboral."
    assert contains_forbidden_sensitive_text(text)
    redacted = redact_contact_text(text)
    assert phone not in redacted
    assert "[redactado]" in redacted


def test_sanitize_keeps_explanation_mentioning_salary_range() -> None:
    raw = FitExplanation(
        explanation="El salario ofertado (36.000 - 50.000) encaja con tu mínimo.",
        strengths=("Python",),
        unmet_requirements=(),
    )

    safe = sanitize_fit_explanation(raw)

    assert safe.explanation == raw.explanation
    assert safe.strengths == raw.strengths


def test_text_reproduces_source_detects_long_description_copy() -> None:
    description = (
        "Descripción larga de la oferta con stack Python y APIs REST "
        "para backend en producto digital."
    )
    copy = f"Resumen: {description}"
    assert text_reproduces_source(copy, description)
