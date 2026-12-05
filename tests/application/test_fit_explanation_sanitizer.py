"""Validación de explicaciones antes de persistir."""

from __future__ import annotations

from job_helper.application.fit_explainer import FitExplanation
from job_helper.application.fit_explanation_sanitizer import sanitize_fit_explanation
from job_helper.domain.offer_fit import ExplanationStatus
from job_helper.domain.sensitive_text import redact_contact_text


def test_sanitize_rejects_contact_in_explanation() -> None:
    raw = FitExplanation(
        explanation="Contacta a hiring@empresa.test para más datos.",
        strengths=("Python",),
        unmet_requirements=(),
    )

    safe = sanitize_fit_explanation(raw)

    assert safe.explanation == ""
    assert safe.strengths == ("Python",)
    assert safe.unmet_requirements == ()
    assert safe.status is ExplanationStatus.PARTIALLY_REJECTED


def test_sanitize_rejects_strength_that_copies_offer_description() -> None:
    description = (
        "Descripción larga de la oferta con stack Python y APIs REST "
        "para backend en producto digital."
    )
    raw = FitExplanation(
        explanation="Encaje razonable.",
        strengths=(description,),
        unmet_requirements=(),
    )

    safe = sanitize_fit_explanation(raw, offer_description=description)

    assert safe.explanation == "Encaje razonable."
    assert safe.strengths == ()


def test_sanitize_rejects_explanation_that_copies_multiline_description() -> None:
    description = (
        "Primer párrafo largo de la oferta con stack Python.\n\n"
        "Segundo párrafo con APIs REST y producto digital."
    )
    echoed = (
        "Primer párrafo largo de la oferta con stack Python. "
        "Segundo párrafo con APIs REST y producto digital."
    )
    raw = FitExplanation(
        explanation=echoed,
        strengths=(),
        unmet_requirements=(),
    )

    safe = sanitize_fit_explanation(raw, offer_description=description)

    assert safe.explanation == ""


def test_sanitize_rejects_copy_of_redacted_prompt_description() -> None:
    description = "Stack Python. Escribe a hiring@empresa.test para dudas."
    prompt_description = redact_contact_text(description)
    raw = FitExplanation(
        explanation=prompt_description,
        strengths=(),
        unmet_requirements=(),
    )

    safe = sanitize_fit_explanation(
        raw,
        offer_description=description,
        prompt_offer_description=prompt_description,
    )

    assert safe.explanation == ""


def test_sanitize_keeps_valid_explanation() -> None:
    raw = FitExplanation(
        explanation="Buen encaje de stack y modalidad.",
        strengths=("Python",),
        unmet_requirements=("Kubernetes",),
    )

    safe = sanitize_fit_explanation(raw)

    assert safe.explanation == raw.explanation
    assert safe.strengths == raw.strengths
    assert safe.unmet_requirements == raw.unmet_requirements
    assert safe.status is ExplanationStatus.EVALUATED
