"""Adaptador GroqAdaptedCvGenerator sin red."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

from job_helper.application.adapted_cv_generator import AdaptedCvText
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
from job_helper.infrastructure.ai.groq_adapted_cv import GroqAdaptedCvGenerator

_CV_BODY = """## Perfil

- Python y APIs REST.

## Experiencia

### Backend — Demo (2022 – actualidad)

- Servicios en Python.
"""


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
        url="https://example.test/job/999",
    )


def test_payload_omits_phone_and_email() -> None:
    response = {
        "status": "ok",
        "professional_title": "Backend",
        "profile_bullets": ["Python"],
        "experience": [
            {
                "role": "Backend",
                "company": "Demo",
                "period": "2022",
                "highlights": ["APIs"],
            },
        ],
        "skill_groups": [{"category": "Backend", "skills": ["Python"]}],
        "education": ["Grado"],
        "languages": ["Español"],
        "user_message": "",
    }
    content = json.dumps(response)
    message = SimpleNamespace(content=content)
    choice = SimpleNamespace(message=message)
    completion = SimpleNamespace(choices=[choice])
    client = MagicMock()
    client.chat.completions.create.return_value = completion
    generator = GroqAdaptedCvGenerator(api_key="k", model="m", client=client)
    outcome = generator.generate(
        _offer(),
        criteria=_criteria(),
        profile_for_prompt="## Stack\n\n- Python\n",
        cv_body_for_prompt=(
            "## Contacto\n\nCorreo: hr@secret.test Tel +34 600 111 222\n\n" + _CV_BODY
        ),
        section_outline=_CV_BODY,
        fit_hints=None,
        output_language="español",
    )
    assert isinstance(outcome, AdaptedCvText)
    user_message = client.chat.completions.create.call_args.kwargs["messages"][1][
        "content"
    ]
    assert "secret.test" not in user_message
    assert "600 111" not in user_message
    assert "cv_model_body" in user_message
    assert "Ada" not in user_message
    assert "cv_section_outline" in user_message
    assert "Martin" not in user_message and "Martín" not in user_message


def test_groq_api_error_surfaces_safe_message() -> None:
    class APIConnectionError(Exception):
        pass

    client = MagicMock()
    client.chat.completions.create.side_effect = APIConnectionError("refused")
    generator = GroqAdaptedCvGenerator(api_key="k", model="m", client=client)
    import pytest

    with pytest.raises(ValueError, match="conectar"):
        generator.generate(
            _offer(),
            criteria=_criteria(),
            profile_for_prompt="## Stack\n\n- Python\n",
            cv_body_for_prompt=_CV_BODY,
            section_outline="## Perfil\n## Experiencia",
            fit_hints=None,
            output_language="español",
        )
