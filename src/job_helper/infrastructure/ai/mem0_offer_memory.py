"""Adaptador Mem0 local del puerto OfferMemory (sin descripción de oferta)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from job_helper.application.offer_memory import OfferMemory
from job_helper.domain.offer_fit import OfferFit
from job_helper.infrastructure.ai.null_offer_memory import NullOfferMemory

_DEFAULT_USER_ID = "job-helper"
_FASTEMBED_MODEL = "BAAI/bge-small-en-v1.5"
_FASTEMBED_DIMS = 384
_KNOWN_IDS_TOP_K = 10_000
_DEFAULT_QDRANT_URL = "http://localhost:6333"
_QDRANT_COLLECTION = "offer_fits"
_EMBEDDINGS_ONLY_LLM: dict[str, Any] = {
    "provider": "lmstudio",
    "config": {
        "model": "job-helper-unused",
        "api_key": "lm-studio",
        "lmstudio_base_url": "http://127.0.0.1:9",
    },
}


class Mem0OfferMemory:
    """Memoria auxiliar local: mismos hechos que SQLite, sin descripción ni contacto."""

    def __init__(
        self,
        *,
        data_dir: str | Path = "data",
        user_id: str = _DEFAULT_USER_ID,
        memory: Any | None = None,
        groq_api_key: str | None = None,
        groq_model: str | None = None,
        qdrant_url: str | None = None,
    ) -> None:
        self._user_id = user_id
        if memory is not None:
            self._memory = memory
            return
        base = Path(data_dir)
        _pin_local_persistence_env(base)
        config = _build_mem0_config(
            base,
            groq_api_key=groq_api_key or os.environ.get("GROQ_API_KEY", ""),
            groq_model=groq_model or os.environ.get("GROQ_MODEL", ""),
            qdrant_url=qdrant_url or os.environ.get("QDRANT_URL", _DEFAULT_QDRANT_URL),
        )
        self._memory = _memory_from_config(config)

    def remember(self, fit: OfferFit) -> None:
        text = _fit_memory_text(fit)
        metadata = {
            "linkedin_id": fit.offer.linkedin_id,
            "score": fit.score,
            "status": fit.status.value,
        }
        self._memory.add(
            [{"role": "user", "content": text}],
            user_id=self._user_id,
            metadata=metadata,
            infer=False,
        )

    def known_ids(self) -> frozenset[str]:
        result = self._memory.get_all(
            filters={"user_id": self._user_id},
            top_k=_KNOWN_IDS_TOP_K,
        )
        ids: set[str] = set()
        for entry in result.get("results", ()):
            if not isinstance(entry, dict):
                continue
            metadata = entry.get("metadata")
            if isinstance(metadata, dict):
                linkedin_id = metadata.get("linkedin_id")
                if isinstance(linkedin_id, str) and linkedin_id:
                    ids.add(linkedin_id)
        return frozenset(ids)


def open_offer_memory(
    *,
    data_dir: str | Path = "data",
    user_id: str = _DEFAULT_USER_ID,
    groq_api_key: str | None = None,
    groq_model: str | None = None,
    qdrant_url: str | None = None,
) -> OfferMemory:
    """Abre Mem0 local o una memoria nula si el SDK no puede arrancar (CB-06)."""
    try:
        return Mem0OfferMemory(
            data_dir=data_dir,
            user_id=user_id,
            groq_api_key=groq_api_key,
            groq_model=groq_model,
            qdrant_url=qdrant_url,
        )
    except Exception:
        return NullOfferMemory()


def _memory_from_config(config: dict[str, Any]) -> Any:
    from mem0 import Memory

    return Memory.from_config(config)


def _pin_local_persistence_env(data_dir: Path) -> None:
    os.environ["MEM0_TELEMETRY"] = "False"
    data_dir.mkdir(parents=True, exist_ok=True)
    mem0_dir = data_dir / "mem0"
    mem0_dir.mkdir(parents=True, exist_ok=True)
    os.environ["MEM0_DIR"] = str(mem0_dir)
    fastembed_cache = data_dir / "fastembed-cache"
    fastembed_cache.mkdir(parents=True, exist_ok=True)
    os.environ["FASTEMBED_CACHE_PATH"] = str(fastembed_cache)
    hf_home = data_dir / "huggingface"
    hf_home.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("HF_HOME", str(hf_home))


def _build_mem0_config(
    data_dir: Path,
    *,
    groq_api_key: str = "",
    groq_model: str = "",
    qdrant_url: str | None = None,
) -> dict[str, Any]:
    resolved_qdrant = qdrant_url or os.environ.get("QDRANT_URL", _DEFAULT_QDRANT_URL)
    qdrant_config: dict[str, Any] = {
        "collection_name": _QDRANT_COLLECTION,
        "url": resolved_qdrant,
        "embedding_model_dims": _FASTEMBED_DIMS,
    }
    api_key = os.environ.get("QDRANT_API_KEY", "").strip()
    if api_key:
        qdrant_config["api_key"] = api_key
    config: dict[str, Any] = {
        "vector_store": {
            "provider": "qdrant",
            "config": qdrant_config,
        },
        "embedder": {
            "provider": "fastembed",
            "config": {"model": _FASTEMBED_MODEL},
        },
        "history_db_path": str(data_dir / "mem0-history.db"),
    }
    if groq_api_key and groq_model:
        config["llm"] = {
            "provider": "groq",
            "config": {
                "model": groq_model,
                "api_key": groq_api_key,
            },
        }
    else:
        config["llm"] = dict(_EMBEDDINGS_ONLY_LLM)
    return config


def _fit_memory_text(fit: OfferFit) -> str:
    strengths = ", ".join(fit.strengths) if fit.strengths else "ninguno"
    gaps = ", ".join(fit.unmet_requirements) if fit.unmet_requirements else "ninguno"
    return (
        f"Oferta {fit.offer.linkedin_id}: puntuación {fit.score}, "
        f"estado {fit.status.value}. "
        f"{fit.explanation} "
        f"Puntos fuertes: {strengths}. "
        f"Requisitos no cubiertos: {gaps}."
    )
