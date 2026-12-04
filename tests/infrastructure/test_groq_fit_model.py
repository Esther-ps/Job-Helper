"""Adaptador GroqFitModel sin red y comprobaciones de .env (escenarios 6 y 7)."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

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
from job_helper.domain.offer_fit import OfferScoreStatus
from job_helper.infrastructure.ai.groq_fit_model import _SYSTEM_PROMPT, GroqFitModel
from job_helper.shared.errors import DomainError

ROOT = Path(__file__).resolve().parent.parent.parent
AI_PACKAGE = ROOT / "src" / "job_helper" / "infrastructure" / "ai"
SRC_PACKAGE = ROOT / "src" / "job_helper"
ENV_EXAMPLE = ROOT / ".env.example"

_SDK_IMPORT = re.compile(r"^\s*(?:from|import)\s+(groq|mem0)\b", re.MULTILINE)


@pytest.fixture
def example_criteria() -> Criteria:
    return Criteria(
        searches=(
            SearchCriteria(
                roles=("desarrollador backend",),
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
        company_trust_signals=("verified_page", "employee_count"),
        accepted_languages=("español", "inglés"),
        preferences=Preferences(
            locations=("Madrid",),
            salary=SalaryPreference(minimum=36_000, desired=50_000),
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


def _offer(linkedin_id: str = "1234567890") -> JobOffer:
    return JobOffer(
        linkedin_id=linkedin_id,
        title="Backend Developer",
        company="Acme",
        location="Madrid",
        modality=WorkModality.REMOTE,
        description="Python y APIs.",
        salary_annual_eur=None,
        seniority="mid",
        contract_type="indefinido",
        sector="software",
        url=f"https://example.test/job/{linkedin_id}",
    )


def _mock_client(*, content: str) -> MagicMock:
    message = SimpleNamespace(content=content)
    choice = SimpleNamespace(message=message)
    completion = SimpleNamespace(choices=[choice])
    client = MagicMock()
    client.chat.completions.create.return_value = completion
    return client


def _model(
    client: MagicMock,
    *,
    api_key: str = "test-api-key",
    model: str = "test-model",
) -> GroqFitModel:
    return GroqFitModel(api_key=api_key, model=model, client=client)


def test_score_maps_mock_completion_to_offer_fit(example_criteria) -> None:
    payload = {
        "score": 82,
        "explanation": "Buen encaje de stack y modalidad.",
        "strengths": ["Python", "remoto"],
        "unmet_requirements": ["Kubernetes"],
    }
    client = _mock_client(content=json.dumps(payload))
    model = _model(client)

    fit = model.score(
        _offer(),
        criteria=example_criteria,
        profile_text="Perfil breve de prueba.",
    )

    assert fit.score == 82
    assert fit.explanation == payload["explanation"]
    assert fit.strengths == tuple(payload["strengths"])
    assert fit.unmet_requirements == tuple(payload["unmet_requirements"])
    assert fit.status == OfferScoreStatus.SEEN
    assert fit.offer.linkedin_id == "1234567890"
    client.chat.completions.create.assert_called_once()


def test_score_uses_json_schema_response_format(example_criteria) -> None:
    client = _mock_client(
        content=json.dumps(
            {
                "score": 70,
                "explanation": "Aceptable.",
                "strengths": [],
                "unmet_requirements": [],
            }
        )
    )
    model = _model(client, model="llama-test")

    model.score(_offer(), criteria=example_criteria, profile_text="texto")

    kwargs = client.chat.completions.create.call_args.kwargs
    assert kwargs["model"] == "llama-test"
    assert kwargs["temperature"] == 0.2
    response_format = kwargs["response_format"]
    assert response_format["type"] == "json_schema"
    schema = response_format["json_schema"]["schema"]
    assert schema["properties"]["score"]["minimum"] == 0
    assert schema["properties"]["score"]["maximum"] == 100
    assert set(schema["required"]) == {
        "score",
        "explanation",
        "strengths",
        "unmet_requirements",
    }
    user_message = kwargs["messages"][1]["content"]
    assert "profile_text" in user_message
    assert "offer" in user_message


def test_system_prompt_does_not_penalize_missing_salary_size_or_trust() -> None:
    assert (
        "No inventes salario anual, tamaño de empresa ni señales de confianza."
        in _SYSTEM_PROMPT
    )
    assert (
        "Si falta salario, tamaño o confianza en la oferta, no penalices ese aspecto."
        in _SYSTEM_PROMPT
    )


def test_score_raises_on_invalid_json(example_criteria) -> None:
    client = _mock_client(content="no es json")
    model = _model(client)

    with pytest.raises(ValueError, match="JSON válido"):
        model.score(_offer(), criteria=example_criteria, profile_text="x")


def test_score_raises_on_score_out_of_range(example_criteria) -> None:
    client = _mock_client(
        content=json.dumps(
            {
                "score": 150,
                "explanation": "x",
                "strengths": [],
                "unmet_requirements": [],
            }
        )
    )
    model = _model(client)

    with pytest.raises(DomainError):
        model.score(_offer(), criteria=example_criteria, profile_text="x")


def test_init_requires_groq_env_when_not_passed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)

    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        GroqFitModel(client=MagicMock())

    monkeypatch.setenv("GROQ_API_KEY", "k")
    with pytest.raises(ValueError, match="GROQ_MODEL"):
        GroqFitModel(client=MagicMock())


def test_injected_client_does_not_instantiate_groq_sdk(
    example_criteria, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_groq(*_args, **_kwargs):
        raise AssertionError("No debe construirse el cliente Groq real en tests.")

    monkeypatch.setattr(
        "job_helper.infrastructure.ai.groq_fit_model.Groq",
        fail_groq,
    )
    client = _mock_client(
        content=json.dumps(
            {
                "score": 60,
                "explanation": "ok",
                "strengths": [],
                "unmet_requirements": [],
            }
        )
    )
    model = GroqFitModel(api_key="k", model="m", client=client)
    model.score(_offer(), criteria=example_criteria, profile_text="p")


def test_groq_and_mem0_sdk_only_imported_under_infrastructure_ai() -> None:
    for path in SRC_PACKAGE.rglob("*.py"):
        if path.is_relative_to(AI_PACKAGE):
            continue
        text = path.read_text(encoding="utf-8")
        match = _SDK_IMPORT.search(text)
        assert match is None, f"{path.relative_to(ROOT)} importa {match.group(1)}"


def _git_check_ignore(relative_path: str) -> int:
    return subprocess.run(
        ["git", "check-ignore", "-q", relative_path],
        cwd=ROOT,
        check=False,
    ).returncode


def test_dot_env_is_gitignored() -> None:
    assert _git_check_ignore(".env") == 0


def test_env_example_declares_empty_groq_variables() -> None:
    text = ENV_EXAMPLE.read_text(encoding="utf-8")
    for key in ("GROQ_API_KEY", "GROQ_MODEL"):
        matching = [line for line in text.splitlines() if line.startswith(f"{key}=")]
        assert len(matching) == 1, f"Falta una única línea {key}= en .env.example"
        line = matching[0]
        assert line == f"{key}=", f"Se esperaba valor vacío en {line}"
        _, _, value = line.partition("=")
        assert value == ""
        assert not value.strip().startswith("gsk_")
