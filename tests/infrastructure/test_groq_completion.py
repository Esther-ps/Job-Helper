from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from job_helper.infrastructure.ai.groq_adapted_cv import GroqAdaptedCvGenerator
from job_helper.infrastructure.ai.groq_completion import groq_completion_message_content


def test_groq_completion_rejects_empty_choices() -> None:
    completion = SimpleNamespace(choices=[])
    with pytest.raises(ValueError, match="respuesta utilizable"):
        groq_completion_message_content(completion)


def test_groq_completion_rejects_empty_content() -> None:
    message = SimpleNamespace(content="   ")
    choice = SimpleNamespace(message=message)
    completion = SimpleNamespace(choices=[choice])
    with pytest.raises(ValueError, match="contenido"):
        groq_completion_message_content(completion)


def test_adapted_cv_generator_handles_empty_choices_without_index_error() -> None:
    client = MagicMock()
    client.chat.completions.create.return_value = SimpleNamespace(choices=[])
    generator = GroqAdaptedCvGenerator(api_key="k", model="m", client=client)
    with pytest.raises(ValueError, match="respuesta utilizable"):
        generator.generate(
            _offer_for_completion_test(),
            criteria=_criteria_for_completion_test(),
            profile_for_prompt="## Stack\n\n- Python\n",
            cv_body_for_prompt="## Perfil\n\n- Python\n",
            section_outline="## Perfil",
            fit_hints=None,
            output_language="español",
        )


def _offer_for_completion_test():
    from job_helper.domain.job_offer import JobOffer, WorkModality

    return JobOffer(
        linkedin_id="1",
        title="Dev",
        company="Acme",
        location="Madrid",
        modality=WorkModality.REMOTE,
        description="Python",
        salary_annual_eur=None,
        seniority="mid",
        contract_type="indefinido",
        sector="software",
        url="https://example.test/job/1",
    )


def _criteria_for_completion_test():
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
    from job_helper.domain.job_offer import WorkModality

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
