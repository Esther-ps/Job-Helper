"""Generación real con Groq (solo si hay GROQ_API_KEY)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from job_helper.application.cover_letter_generator import CoverLetterText
from job_helper.application.cover_letter_service import (
    CoverLetterRequest,
    generate_cover_letter,
    load_cover_letter_template,
)
from job_helper.domain.offer_fit import (
    ExplanationFieldStatuses,
    ExplanationStatus,
    OfferDimensionScores,
    OfferFit,
    OfferScoreStatus,
)
from job_helper.infrastructure.ai.groq_cover_letter import open_cover_letter_generator
from job_helper.infrastructure.storage.criteria import load_criteria

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(
    not os.getenv("GROQ_API_KEY"),
    reason="GROQ_API_KEY no configurada",
)


def test_live_groq_cover_letter_is_grounded_and_usable() -> None:
    generator = open_cover_letter_generator()
    if generator is None:
        pytest.skip("Cliente Groq no disponible")
    profile_path = ROOT / "profile.example.md"
    if not profile_path.is_file():
        pytest.skip("profile.example.md no encontrado")
    profile_text = profile_path.read_text(encoding="utf-8")
    criteria_path = ROOT / "criteria.example.yaml"
    criteria = load_criteria(criteria_path)
    from job_helper.domain.job_offer import JobOffer, WorkModality

    offer = JobOffer(
        linkedin_id="live-test",
        title="Python Backend Developer",
        company="Example Corp",
        location="Madrid",
        modality=WorkModality.REMOTE,
        description=(
            "Buscamos desarrollador backend con Python, APIs REST y SQL. "
            "Trabajo remoto y equipo ágil."
        ),
        salary_annual_eur=45_000,
        seniority="mid",
        contract_type="indefinido",
        sector="software",
        url="https://example.test/job/live",
    )
    fit = OfferFit(
        offer=offer,
        score=78,
        dimension_scores=OfferDimensionScores(
            stack_fit=80,
            seniority=70,
            modality_and_location=85,
            salary=75,
            company_trust=70,
            company_size=80,
        ),
        explanation="Encaje razonable en stack Python.",
        strengths=("Python", "APIs"),
        unmet_requirements=(),
        status=OfferScoreStatus.SEEN,
        explanation_fields=ExplanationFieldStatuses.uniform(
            ExplanationStatus.EVALUATED,
        ),
    )
    template = load_cover_letter_template(ROOT / "templates" / "cover_letter.md")
    outcome = generate_cover_letter(
        CoverLetterRequest(
            fit=fit,
            criteria=criteria,
            profile_text=profile_text,
            template_reference=template[:500],
        ),
        generator=generator,
    )
    assert isinstance(outcome, CoverLetterText)
    assert len(outcome.markdown) > 200
    lowered = outcome.markdown.lower()
    assert "asunto" in lowered or "subject" in lowered
    assert "@" not in outcome.markdown
