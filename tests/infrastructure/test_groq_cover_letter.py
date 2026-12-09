"""Adaptador GroqCoverLetterGenerator sin red."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

from job_helper.application.cover_letter_generator import CoverLetterText
from job_helper.domain.criteria import (
    CompanySizeRange,
    Criteria,
    Exclusions,
    ExecutionLimits,
    Preferences,
    RubricWeights,
    SalaryPreference,
    ScoringRules,
    SearchCriteria,
)
from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.infrastructure.ai.groq_cover_letter import GroqCoverLetterGenerator


def _criteria() -> Criteria:
    return Criteria(
        searches=(
            SearchCriteria(
                roles=("backend",),
                locations=("Madrid",),
                modalities=(WorkModality.REMOTE,),
                posted_within="f_TPR=r86400",
            ),
        ),
        limits=ExecutionLimits(
            max_searches=3,
            max_offers_opened=30,
            max_profiles_visited=3,
            fit_threshold=70,
        ),
        company_trust_signals=(),
        accepted_languages=("español",),
        preferences=Preferences(
            locations=(),
            salary=SalaryPreference(minimum=30_000, desired=45_000),
            primary_modality=WorkModality.REMOTE,
            company_size=(CompanySizeRange(minimum=11, maximum=50),),
        ),
        exclusions=Exclusions(
            title_words=(),
            description_words=(),
            technologies=(),
            required_languages=(),
            seniority=(),
            companies=(),
            sectors=(),
            contract_types=(),
            locations=(),
        ),
        rubric=RubricWeights(
            stack_fit=30,
            seniority=15,
            modality_and_location=15,
            salary=15,
            company_trust=15,
            company_size=10,
        ),
        rules=ScoringRules(missing_salary_does_not_penalize=True),
    )


def _offer() -> JobOffer:
    return JobOffer(
        linkedin_id="999",
        title="Developer",
        company="Acme",
        location="Madrid",
        modality=WorkModality.REMOTE,
        description="Python.",
        salary_annual_eur=None,
        seniority="mid",
        contract_type="indefinido",
        sector="software",
        url="https://example.test/job/999?email=hr@secret.test",
    )


def test_groq_payload_omits_url_and_redacts_profile_contact() -> None:
    letter = """**Asunto: Candidatura**

Estimado equipo:

Cuerpo.

Atentamente.
"""
    content = json.dumps(
        {"status": "ok", "letter_markdown": letter, "user_message": ""},
    )
    message = SimpleNamespace(content=content)
    choice = SimpleNamespace(message=message)
    completion = SimpleNamespace(choices=[choice])
    client = MagicMock()
    client.chat.completions.create.return_value = completion
    generator = GroqCoverLetterGenerator(
        api_key="k",
        model="m",
        client=client,
    )
    outcome = generator.generate(
        _offer(),
        criteria=_criteria(),
        profile_for_prompt="## Stack\n\n- Python\n",
        fit_hints=None,
        template_reference="tpl",
        output_language="español",
    )
    assert isinstance(outcome, CoverLetterText)
    user_message = client.chat.completions.create.call_args.kwargs["messages"][1][
        "content"
    ]
    assert "linkedin_id" not in user_message
    assert "secret.test" not in user_message
    assert "url" not in user_message
