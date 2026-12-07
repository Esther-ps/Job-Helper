"""Adaptador GroqFitExplainer sin red y comprobaciones de .env (escenarios 6 y 7)."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from job_helper.application.fit_explainer import FitExplanation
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
from job_helper.infrastructure.ai.groq_fit_model import (
    GroqFitExplainer,
    _system_prompt,
)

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


def _explainer(
    client: MagicMock,
    *,
    api_key: str = "test-api-key",
    model: str = "test-model",
) -> GroqFitExplainer:
    return GroqFitExplainer(api_key=api_key, model=model, client=client)


def test_explain_omits_url_and_linkedin_id_from_groq_payload(example_criteria) -> None:
    client = _mock_client(
        content=json.dumps(
            {
                "explanation": "Encaje aceptable.",
                "strengths": [],
                "unmet_requirements": [],
            }
        )
    )
    explainer = _explainer(client)
    linkedin_id = "9876543210"
    offer = _offer(linkedin_id=linkedin_id).model_copy(
        update={
            "url": (
                "https://jobs.example.test/apply"
                "?jobId=abc&contact=recruiter@secret.test"
            ),
        }
    )

    explainer.explain(
        offer,
        criteria=example_criteria,
        profile_text="Perfil breve.",
        score=70,
    )

    user_message = client.chat.completions.create.call_args.kwargs["messages"][1][
        "content"
    ]
    payload = json.loads(user_message)
    offer_block = payload["job_offer"]
    assert "url" not in offer_block
    assert "linkedin_id" not in offer_block
    assert linkedin_id not in user_message
    assert "recruiter@secret.test" not in user_message
    assert "jobs.example.test/apply" not in user_message


def test_explain_redacts_contact_before_sending_payload(example_criteria) -> None:
    client = _mock_client(
        content=json.dumps(
            {
                "explanation": "Encaje aceptable.",
                "strengths": [],
                "unmet_requirements": [],
            }
        )
    )
    explainer = _explainer(client)
    offer = _offer()
    offer_with_contact = offer.model_copy(
        update={"description": "Stack Python. Contacto hiring@secret.test"}
    )

    explainer.explain(
        offer_with_contact,
        criteria=example_criteria,
        profile_text="Perfil con ana@ejemplo.es y 612345678.",
        score=70,
    )

    user_message = client.chat.completions.create.call_args.kwargs["messages"][1][
        "content"
    ]
    assert "hiring@secret.test" not in user_message
    assert "ana@ejemplo.es" not in user_message
    assert "612345678" not in user_message


def test_explain_maps_mock_completion_to_fit_explanation(example_criteria) -> None:
    payload = {
        "explanation": "Buen encaje de stack y modalidad.",
        "strengths": ["Python", "remoto"],
        "unmet_requirements": ["Kubernetes"],
    }
    client = _mock_client(content=json.dumps(payload))
    explainer = _explainer(client)

    result = explainer.explain(
        _offer(),
        criteria=example_criteria,
        profile_text="Perfil breve de prueba.",
        score=82,
    )

    assert isinstance(result, FitExplanation)
    assert result.explanation == payload["explanation"]
    assert result.strengths == tuple(payload["strengths"])
    assert result.unmet_requirements == tuple(payload["unmet_requirements"])
    client.chat.completions.create.assert_called_once()


def test_explain_ignores_score_field_in_model_json(example_criteria) -> None:
    payload = {
        "score": 99,
        "explanation": "El modelo intentó fijar puntuación.",
        "strengths": [],
        "unmet_requirements": [],
    }
    client = _mock_client(content=json.dumps(payload))
    explainer = _explainer(client)

    result = explainer.explain(
        _offer(),
        criteria=example_criteria,
        profile_text="texto",
        score=42,
    )

    assert result.explanation == payload["explanation"]
    assert not hasattr(result, "score")


def test_explain_uses_json_schema_without_score(example_criteria) -> None:
    client = _mock_client(
        content=json.dumps(
            {
                "explanation": "Aceptable.",
                "strengths": [],
                "unmet_requirements": [],
            }
        )
    )
    explainer = _explainer(client, model="llama-test")

    explainer.explain(
        _offer(),
        criteria=example_criteria,
        profile_text="texto",
        score=70,
    )

    kwargs = client.chat.completions.create.call_args.kwargs
    assert kwargs["model"] == "llama-test"
    assert kwargs["temperature"] == 0
    response_format = kwargs["response_format"]
    assert response_format["type"] == "json_schema"
    schema = response_format["json_schema"]["schema"]
    assert "score" not in schema["properties"]
    assert set(schema["required"]) == {
        "explanation",
        "strengths",
        "unmet_requirements",
    }
    user_message = kwargs["messages"][1]["content"]
    assert "domain_score" in user_message
    assert '"domain_score": 70' in user_message
    assert "candidate_profile" in user_message
    assert "job_offer" in user_message
    assert "dimension_scores" in user_message


def test_system_prompt_does_not_penalize_missing_salary_when_rule_allows() -> None:
    prompt = _system_prompt(
        rules=ScoringRules(missing_salary_does_not_penalize=True),
    )
    assert (
        "No inventes salario anual, tamaño de empresa ni señales de confianza."
        in prompt
    )
    assert "no lo presentes como penalización" in prompt


def test_system_prompt_allows_missing_salary_penalty_when_rule_disabled() -> None:
    prompt = _system_prompt(
        rules=ScoringRules(missing_salary_does_not_penalize=False),
    )
    assert "puede ser baja en esa dimensión" in prompt


def test_system_prompt_does_not_recalculate_domain_score() -> None:
    prompt = _system_prompt(rules=ScoringRules(missing_salary_does_not_penalize=True))
    assert "no las recalcules" in prompt
    assert "reglas objetivas" in prompt


def test_explain_system_prompt_reflects_criteria_salary_rule(example_criteria) -> None:
    client = _mock_client(
        content=json.dumps(
            {
                "explanation": "Encaje aceptable.",
                "strengths": [],
                "unmet_requirements": [],
            }
        )
    )
    explainer = _explainer(client)
    strict_rules = example_criteria.model_copy(
        update={
            "rules": ScoringRules(missing_salary_does_not_penalize=False),
        }
    )

    explainer.explain(
        _offer(),
        criteria=strict_rules,
        profile_text="Perfil breve.",
        score=40,
    )

    system_message = client.chat.completions.create.call_args.kwargs["messages"][0][
        "content"
    ]
    assert "puede ser baja en esa dimensión" in system_message


def test_explain_rejects_empty_explanation(example_criteria) -> None:
    client = _mock_client(
        content=json.dumps(
            {
                "explanation": "   ",
                "strengths": [],
                "unmet_requirements": [],
            }
        )
    )
    explainer = _explainer(client)

    with pytest.raises(ValueError, match="esquema esperado"):
        explainer.explain(
            _offer(),
            criteria=example_criteria,
            profile_text="x",
            score=50,
        )


def test_explain_raises_on_invalid_json(example_criteria) -> None:
    client = _mock_client(content="no es json")
    explainer = _explainer(client)

    with pytest.raises(ValueError, match="JSON válido"):
        explainer.explain(
            _offer(),
            criteria=example_criteria,
            profile_text="x",
            score=50,
        )


def test_open_fit_explainer_returns_none_without_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from job_helper.infrastructure.ai.groq_fit_model import open_fit_explainer

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    assert open_fit_explainer() is None


def test_open_fit_explainer_builds_when_env_complete(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from job_helper.infrastructure.ai.groq_fit_model import open_fit_explainer

    monkeypatch.setenv("GROQ_API_KEY", "k")
    monkeypatch.setenv("GROQ_MODEL", "m")
    explainer = open_fit_explainer()
    assert explainer is not None


def test_open_fit_explainer_returns_none_when_client_init_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from job_helper.infrastructure.ai.groq_fit_model import (
        GroqFitExplainer,
        open_fit_explainer,
    )

    monkeypatch.setenv("GROQ_API_KEY", "k")
    monkeypatch.setenv("GROQ_MODEL", "m")

    def broken_groq(**_kwargs: object) -> None:
        raise TypeError("invalid base_url")

    monkeypatch.setattr(
        "job_helper.infrastructure.ai.groq_fit_model.Groq",
        broken_groq,
    )
    assert open_fit_explainer() is None

    with pytest.raises(ValueError, match="inicializar el cliente Groq"):
        GroqFitExplainer(api_key="k", model="m")


def test_init_requires_groq_env_when_not_passed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)

    with pytest.raises(ValueError, match="clave del proveedor Groq"):
        GroqFitExplainer(client=MagicMock())

    monkeypatch.setenv("GROQ_API_KEY", "k")
    with pytest.raises(ValueError, match="modelo Groq"):
        GroqFitExplainer(client=MagicMock())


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
                "explanation": "ok",
                "strengths": [],
                "unmet_requirements": [],
            }
        )
    )
    explainer = GroqFitExplainer(api_key="k", model="m", client=client)
    explainer.explain(
        _offer(),
        criteria=example_criteria,
        profile_text="p",
        score=60,
    )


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
    assert "explicación de encaje" in text or "explicacion de encaje" in text.lower()
    for key in ("GROQ_API_KEY", "GROQ_MODEL"):
        matching = [line for line in text.splitlines() if line.startswith(f"{key}=")]
        assert len(matching) == 1, f"Falta una única línea {key}= en .env.example"
        line = matching[0]
        assert line == f"{key}=", f"Se esperaba valor vacío en {line}"
        _, _, value = line.partition("=")
        assert value == ""
        assert not value.strip().startswith("gsk_")
