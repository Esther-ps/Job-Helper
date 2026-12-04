"""Validación de explicaciones antes de persistir."""

from __future__ import annotations

from job_helper.application.fit_explainer import FitExplanation
from job_helper.application.fit_explanation_sanitizer import sanitize_fit_explanation


def test_sanitize_rejects_contact_in_explanation() -> None:
    raw = FitExplanation(
        explanation="Contacta a hiring@empresa.test para más datos.",
        strengths=("Python",),
        unmet_requirements=(),
    )

    safe = sanitize_fit_explanation(raw)

    assert safe.explanation == ""
    assert safe.strengths == ()
    assert safe.unmet_requirements == ()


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


def test_sanitize_keeps_valid_explanation() -> None:
    raw = FitExplanation(
        explanation="Buen encaje de stack y modalidad.",
        strengths=("Python",),
        unmet_requirements=("Kubernetes",),
    )

    safe = sanitize_fit_explanation(raw)

    assert safe == raw
