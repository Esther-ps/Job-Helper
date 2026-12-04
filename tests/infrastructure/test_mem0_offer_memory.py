"""Adaptador Mem0OfferMemory sin red (CB-06: construcción sin GROQ_API_KEY)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from job_helper.infrastructure.ai.mem0_offer_memory import (
    Mem0OfferMemory,
    _build_mem0_config,
)


def test_build_mem0_config_uses_fastembed_without_groq_llm(tmp_path: Path) -> None:
    config = _build_mem0_config(tmp_path, groq_api_key="", groq_model="")

    assert config["embedder"]["provider"] == "fastembed"
    assert "llm" not in config


def test_build_mem0_config_adds_groq_llm_only_when_both_set(tmp_path: Path) -> None:
    without = _build_mem0_config(tmp_path, groq_api_key="", groq_model="k")
    assert "llm" not in without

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
        "job_helper.infrastructure.ai.mem0_offer_memory.Memory.from_config",
        side_effect=fake_from_config,
    ):
        Mem0OfferMemory(data_dir=tmp_path)

    config = captured["config"]
    assert config["embedder"]["provider"] == "fastembed"
    assert "llm" not in config


def test_injected_memory_skips_from_config(tmp_path: Path) -> None:
    memory = MagicMock()
    store = Mem0OfferMemory(data_dir=tmp_path, memory=memory)
    assert store._memory is memory
