"""Adaptador Groq del puerto FitModel (única capa que importa el SDK groq)."""

from __future__ import annotations

import json
import os
from typing import Any

from groq import Groq

from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.offer_fit import (
    OfferFit,
    OfferScoreStatus,
    validate_fit_score,
)

_SYSTEM_PROMPT = """\
Eres un evaluador de encaje entre ofertas de empleo y un perfil profesional.
Devuelve solo JSON válido según el esquema solicitado.
Reglas:
- Puntuación entera de 0 a 100 según la rúbrica (los pesos suman 100).
- No inventes salario anual, tamaño de empresa ni señales de confianza.
- Si falta salario, tamaño o confianza en la oferta, no penalices ese aspecto.
- La explicación debe ser breve (1-3 frases).
- strengths y unmet_requirements: listas de frases cortas (pueden estar vacías).
"""

_RESPONSE_SCHEMA: dict[str, Any] = {
    "name": "offer_fit_score",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "score": {
                "type": "integer",
                "minimum": 0,
                "maximum": 100,
            },
            "explanation": {"type": "string"},
            "strengths": {
                "type": "array",
                "items": {"type": "string"},
            },
            "unmet_requirements": {
                "type": "array",
                "items": {"type": "string"},
            },
        },
        "required": [
            "score",
            "explanation",
            "strengths",
            "unmet_requirements",
        ],
        "additionalProperties": False,
    },
}


class GroqFitModel:
    """Puntúa ofertas con la API de chat de Groq."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        client: Groq | None = None,
    ) -> None:
        resolved_key = api_key or os.environ.get("GROQ_API_KEY")
        if not resolved_key:
            msg = "Falta la variable de entorno GROQ_API_KEY."
            raise ValueError(msg)
        resolved_model = model or os.environ.get("GROQ_MODEL")
        if not resolved_model:
            msg = "Falta la variable de entorno GROQ_MODEL."
            raise ValueError(msg)
        self._model = resolved_model
        self._client = client if client is not None else Groq(api_key=resolved_key)

    def score(
        self,
        offer: JobOffer,
        *,
        criteria: Criteria,
        profile_text: str,
    ) -> OfferFit:
        payload = {
            "rubric": criteria.rubric.model_dump(),
            "preferences": criteria.preferences.model_dump(mode="json"),
            "company_trust_signals": list(criteria.company_trust_signals),
            "rules": criteria.rules.model_dump(),
            "accepted_languages": list(criteria.accepted_languages),
            "profile_text": profile_text,
            "offer": _offer_for_prompt(offer),
        }
        user_content = json.dumps(payload, ensure_ascii=False, indent=2)
        completion = self._client.chat.completions.create(
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            model=self._model,
            response_format={
                "type": "json_schema",
                "json_schema": _RESPONSE_SCHEMA,
            },
            temperature=0.2,
        )
        raw_content = completion.choices[0].message.content
        if not raw_content:
            msg = "El modelo no devolvió contenido."
            raise ValueError(msg)
        return _parse_completion(raw_content, offer=offer)


def _offer_for_prompt(offer: JobOffer) -> dict[str, Any]:
    data = offer.model_dump(mode="json")
    return data


def _parse_completion(raw_content: str, *, offer: JobOffer) -> OfferFit:
    try:
        data = json.loads(raw_content)
    except json.JSONDecodeError as exc:
        msg = "La respuesta del modelo no es JSON válido."
        raise ValueError(msg) from exc
    if not isinstance(data, dict):
        msg = "La respuesta del modelo no es un objeto JSON."
        raise ValueError(msg)
    try:
        score = int(data["score"])
        explanation = str(data["explanation"])
        strengths = tuple(str(item) for item in data["strengths"])
        unmet = tuple(str(item) for item in data["unmet_requirements"])
    except (KeyError, TypeError, ValueError) as exc:
        msg = "La respuesta del modelo no cumple el esquema esperado."
        raise ValueError(msg) from exc
    validate_fit_score(score)
    return OfferFit(
        offer=offer,
        score=score,
        explanation=explanation,
        strengths=strengths,
        unmet_requirements=unmet,
        status=OfferScoreStatus.SEEN,
    )
