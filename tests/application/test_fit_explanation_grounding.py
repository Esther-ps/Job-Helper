"""Anclaje de explicaciones Groq a la oferta documentada."""

from __future__ import annotations

from job_helper.application.fit_explainer import FitExplanation
from job_helper.application.fit_explanation_grounding import (
    grounded_fit_explanation,
    stored_explanation_needs_regeneration,
)
from job_helper.application.fit_explanation_sanitizer import sanitize_fit_explanation
from job_helper.domain.dimension_status import (
    DimensionValueStatus,
    OfferDimensionStatuses,
)
from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.domain.offer_fit import ExplanationStatus, OfferDimensionScores

_PROFILE = """## Stack

### Dominio desarrollo
Python, TypeScript, Node.js

## Experiencia

**desarrollo (junior):** text
"""

_DIMS_54 = OfferDimensionScores(
    stack_fit=5,
    seniority=50,
    modality_and_location=75,
    salary=100,
    company_trust=60,
    company_size=100,
)
_STATUSES_LIMITED = OfferDimensionStatuses(
    stack_fit=DimensionValueStatus.EVALUATED,
    seniority=DimensionValueStatus.UNKNOWN,
    modality_and_location=DimensionValueStatus.UNKNOWN,
    salary=DimensionValueStatus.UNKNOWN,
    company_trust=DimensionValueStatus.EVALUATED,
    company_size=DimensionValueStatus.EVALUATED,
)

_DIMS_ZERO_STACK = OfferDimensionScores(
    stack_fit=0,
    seniority=50,
    modality_and_location=75,
    salary=100,
    company_trust=50,
    company_size=50,
)


def _graduate_offer() -> JobOffer:
    return JobOffer(
        linkedin_id="4496949680",
        title="Graduate software engineer",
        company="",
        location="",
        modality=WorkModality.UNKNOWN,
        description="",
        salary_annual_eur=None,
        seniority="",
        contract_type="",
        sector="",
        url="https://example.test/4496949680",
    )


def test_rejects_profile_stack_attributed_to_sparse_offer() -> None:
    raw = FitExplanation(
        explanation=(
            "Compatible con Python, TypeScript y Node.js; encaje junior razonable."
        ),
        strengths=("Python y TypeScript",),
        unmet_requirements=(),
    )
    offer = _graduate_offer()

    grounded = grounded_fit_explanation(
        raw,
        offer=offer,
        profile_text=_PROFILE,
        domain_score=54,
        dimension_scores=_DIMS_54,
        dimension_statuses=_STATUSES_LIMITED,
    )

    assert "Python" not in grounded.explanation
    assert "TypeScript" not in grounded.explanation
    assert grounded.strengths == ()
    assert "no puede determinarse" in grounded.explanation.lower()


def test_sanitize_applies_grounding_with_dimensions() -> None:
    raw = FitExplanation(
        explanation="Buen encaje con Python.",
        strengths=(),
        unmet_requirements=(),
    )
    offer = _graduate_offer()

    safe = sanitize_fit_explanation(
        raw,
        offer=offer,
        profile_text=_PROFILE,
        domain_score=46,
        dimension_scores=_DIMS_ZERO_STACK,
        dimension_statuses=_STATUSES_LIMITED,
    )

    assert safe.status is ExplanationStatus.EVALUATED
    assert "Python" not in safe.explanation
    assert "no puede determinarse" in safe.explanation.lower()


def test_rejects_candidate_framing_in_strengths() -> None:
    raw = FitExplanation(
        explanation="Encaje moderado.",
        strengths=("Modalidad remota coincide con tu preferencia",),
        unmet_requirements=(),
    )
    offer = _graduate_offer()
    grounded = grounded_fit_explanation(
        raw,
        offer=offer,
        profile_text=_PROFILE,
        domain_score=46,
        dimension_scores=_DIMS_ZERO_STACK,
        dimension_statuses=_STATUSES_LIMITED,
    )
    assert grounded.strengths == ()


def test_stored_bad_explanation_flags_regeneration() -> None:
    offer = _graduate_offer()
    assert stored_explanation_needs_regeneration(
        explanation="Encaje con Python y perfil junior.",
        strengths=("Node.js",),
        unmet_requirements=(),
        offer=offer,
        profile_text=_PROFILE,
        domain_score=54,
        dimension_scores=_DIMS_54,
        dimension_statuses=_STATUSES_LIMITED,
    )


def test_local_three_offer_scenarios_without_profile_bleed() -> None:
    """Escenarios alineados con las tres ofertas SQLite (sin red)."""
    scenarios = (
        (
            "4496949680",
            "Graduate software engineer",
            54,
            _DIMS_54,
        ),
        (
            "4487317784",
            "Associate Software Engineer (.NET)",
            46,
            OfferDimensionScores(
                stack_fit=11,
                seniority=50,
                modality_and_location=50,
                salary=100,
                company_trust=50,
                company_size=50,
            ),
        ),
        (
            "4497384313",
            "Ingeniero/a de Desarrollo de Software - 100% TELETRABAJO",
            46,
            _DIMS_ZERO_STACK,
        ),
    )
    for linkedin_id, title, score, dims in scenarios:
        offer = JobOffer(
            linkedin_id=linkedin_id,
            title=title,
            company="",
            location="",
            modality=WorkModality.UNKNOWN,
            description="",
            salary_annual_eur=None,
            seniority="",
            contract_type="",
            sector="",
            url=f"https://example.test/{linkedin_id}",
        )
        raw = FitExplanation(
            explanation="Python, TypeScript y Node.js encajan con la oferta.",
            strengths=("Perfil junior compatible",),
            unmet_requirements=(),
        )
        grounded = grounded_fit_explanation(
            raw,
            offer=offer,
            profile_text=_PROFILE,
            domain_score=score,
            dimension_scores=dims,
            dimension_statuses=_STATUSES_LIMITED,
        )
        blob = grounded.explanation.lower()
        assert "python" not in blob
        assert "typescript" not in blob
        assert "node.js" not in blob
        assert str(score) in grounded.explanation
