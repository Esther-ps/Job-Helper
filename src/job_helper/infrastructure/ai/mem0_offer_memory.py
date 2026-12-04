"""Adaptador Mem0 local del puerto OfferMemory (sin descripción de oferta)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from mem0 import Memory

from job_helper.domain.offer_fit import OfferFit

_DEFAULT_USER_ID = "job-helper"
_FASTEMBED_MODEL = "BAAI/bge-small-en-v1.5"
_FASTEMBED_DIMS = 384
_KNOWN_IDS_TOP_K = 10_000


class Mem0OfferMemory:
    """Memoria auxiliar local: mismos hechos que SQLite, sin descripción ni contacto."""

    def __init__(
        self,
        *,
        data_dir: str | Path = "data",
        user_id: str = _DEFAULT_USER_ID,
        memory: Memory | None = None,
        groq_api_key: str | None = None,
        groq_model: str | None = None,
    ) -> None:
        self._user_id = user_id
        if memory is not None:
            self._memory = memory
            return
        base = Path(data_dir)
        base.mkdir(parents=True, exist_ok=True)
        config = _build_mem0_config(
            base,
            groq_api_key=groq_api_key or os.environ.get("GROQ_API_KEY", ""),
            groq_model=groq_model or os.environ.get("GROQ_MODEL", ""),
        )
        self._memory = Memory.from_config(config)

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


def _build_mem0_config(
    data_dir: Path,
    *,
    groq_api_key: str,
    groq_model: str,
) -> dict[str, Any]:
    if not groq_api_key:
        msg = "Falta la variable de entorno GROQ_API_KEY para inicializar Mem0."
        raise ValueError(msg)
    if not groq_model:
        msg = "Falta la variable de entorno GROQ_MODEL para inicializar Mem0."
        raise ValueError(msg)
    return {
        "vector_store": {
            "provider": "qdrant",
            "config": {
                "collection_name": "offer_fits",
                "path": str(data_dir / "mem0-qdrant"),
                "on_disk": True,
                "embedding_model_dims": _FASTEMBED_DIMS,
            },
        },
        "embedder": {
            "provider": "fastembed",
            "config": {"model": _FASTEMBED_MODEL},
        },
        "llm": {
            "provider": "groq",
            "config": {
                "model": groq_model,
                "api_key": groq_api_key,
            },
        },
        "history_db_path": str(data_dir / "mem0-history.db"),
    }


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
