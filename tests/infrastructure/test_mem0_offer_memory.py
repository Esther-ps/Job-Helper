"""Adaptador Mem0OfferMemory sin red (CB-06: construcción sin GROQ_API_KEY)."""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from openai import OpenAIError

from job_helper.application.offer_scoring import score_offers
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
from job_helper.domain.offer_scoring import score_offer
from job_helper.infrastructure.ai.mem0_offer_memory import (
    Mem0OfferMemory,
    _build_mem0_config,
    _pin_local_persistence_env,
    open_offer_memory,
)
from job_helper.infrastructure.ai.null_offer_memory import NullOfferMemory
from job_helper.infrastructure.storage.offer_score_sqlite import SqliteOfferScoreStore

_MEM0_CREDENTIALS_ERROR = (
    "Missing credentials. Please pass an `api_key`, `workload_identity`, "
    "`admin_api_key`, or set the `OPENAI_API_KEY` or `OPENAI_ADMIN_KEY` "
    "environment variable."
)


def test_pin_local_persistence_disables_telemetry_and_pins_hf_home(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MEM0_TELEMETRY", "True")
    monkeypatch.delenv("HF_HOME", raising=False)
    monkeypatch.delenv("FASTEMBED_CACHE_PATH", raising=False)
    _pin_local_persistence_env(tmp_path)
    assert os.environ["MEM0_TELEMETRY"] == "False"
    assert Path(os.environ["HF_HOME"]) == tmp_path / "huggingface"
    assert Path(os.environ["FASTEMBED_CACHE_PATH"]) == tmp_path / "fastembed-cache"
    assert Path(os.environ["MEM0_DIR"]) == tmp_path / "mem0"


def test_build_mem0_config_uses_qdrant_url_from_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("QDRANT_URL", "http://qdrant.test:6333")
    config = _build_mem0_config(tmp_path, groq_api_key="", groq_model="")
    assert config["vector_store"]["config"]["url"] == "http://qdrant.test:6333"


def test_build_mem0_config_uses_fastembed_without_groq_llm(tmp_path: Path) -> None:
    config = _build_mem0_config(tmp_path, groq_api_key="", groq_model="")

    assert config["embedder"]["provider"] == "fastembed"
    assert config["llm"]["provider"] == "lmstudio"
    assert config["vector_store"]["config"]["url"] == "http://localhost:6333"
    assert "path" not in config["vector_store"]["config"]
    assert config["history_db_path"] == str(tmp_path / "mem0-history.db")


def test_build_mem0_config_adds_groq_llm_only_when_both_set(tmp_path: Path) -> None:
    without = _build_mem0_config(tmp_path, groq_api_key="", groq_model="k")
    assert without["llm"]["provider"] == "lmstudio"

    with_llm = _build_mem0_config(
        tmp_path,
        groq_api_key="secret",
        groq_model="llama-test",
    )
    assert with_llm["llm"]["provider"] == "groq"
    assert with_llm["llm"]["config"]["model"] == "llama-test"


def test_constructs_without_groq_api_key(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    captured: dict = {}

    def fake_from_config(config: dict) -> MagicMock:
        captured["config"] = config
        return MagicMock()

    with patch(
        "job_helper.infrastructure.ai.mem0_offer_memory._memory_from_config",
        side_effect=fake_from_config,
    ):
        Mem0OfferMemory(data_dir=tmp_path)

    config = captured["config"]
    assert config["embedder"]["provider"] == "fastembed"
    assert config["llm"]["provider"] == "lmstudio"


def test_open_offer_memory_uses_embeddings_only_llm_without_groq_credentials(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    captured: dict = {}

    def fake_from_config(config: dict) -> MagicMock:
        captured["config"] = config
        return MagicMock()

    with patch(
        "job_helper.infrastructure.ai.mem0_offer_memory._memory_from_config",
        side_effect=fake_from_config,
    ):
        offer_memory = open_offer_memory(data_dir=tmp_path)

    assert not isinstance(offer_memory, NullOfferMemory)
    assert captured["config"]["llm"]["provider"] == "lmstudio"


def test_injected_memory_skips_from_config(tmp_path: Path) -> None:
    memory = MagicMock()
    store = Mem0OfferMemory(data_dir=tmp_path, memory=memory)
    assert store._memory is memory


def test_open_offer_memory_falls_back_on_real_mem0_constructor_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    with patch(
        "job_helper.infrastructure.ai.mem0_offer_memory._memory_from_config",
        side_effect=OpenAIError(_MEM0_CREDENTIALS_ERROR),
    ):
        offer_memory = open_offer_memory(data_dir=tmp_path)

    assert isinstance(offer_memory, NullOfferMemory)


def test_scoring_persists_when_mem0_constructor_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    with patch(
        "job_helper.infrastructure.ai.mem0_offer_memory._memory_from_config",
        side_effect=OpenAIError(_MEM0_CREDENTIALS_ERROR),
    ):
        offer_memory = open_offer_memory(data_dir=tmp_path)

    db = tmp_path / "offer-scores.sqlite"
    score_store = SqliteOfferScoreStore(db)
    offer = JobOffer(
        linkedin_id="mem0-down",
        title="Backend Developer",
        company="Acme",
        location="Madrid",
        modality=WorkModality.REMOTE,
        description="Stack Python mid remoto.",
        salary_annual_eur=None,
        seniority="mid",
        contract_type="indefinido",
        sector="software",
        url="https://example.test/job/mem0-down",
    )
    criteria = Criteria(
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
        company_trust_signals=("verified_page",),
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
    profile_text = """## Stack

### En aprendizaje

Python

mid remoto
"""

    result = score_offers(
        offers=(offer,),
        criteria=criteria,
        profile_text=profile_text,
        score_store=score_store,
        offer_memory=offer_memory,
        fit_explainer=None,
    )

    fits = result.above_threshold
    assert len(fits) == 1
    assert (
        fits[0].score
        == score_offer(offer, criteria=criteria, profile_text=profile_text).total
    )
    record = score_store.get("mem0-down")
    assert record is not None
    assert record.score == fits[0].score
    assert "mem0-down" in score_store.seen_ids()
