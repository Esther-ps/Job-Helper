"""Adaptador Groq del puerto FitExplainer (única capa que importa el SDK groq)."""

from __future__ import annotations

import json
import os
from typing import Any

from groq import Groq

from job_helper.application.fit_explainer import FitExplanation
from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.sensitive_text import redact_contact_text, redact_offer_mapping

_SYSTEM_PROMPT = """\
Eres un asistente que explica el encaje entre ofertas de empleo y un perfil \
profesional.
La puntuación 0-100 ya está calculada con reglas objetivas; no la recalcules \
ni la contradigas.
Devuelve solo JSON válido según el esquema solicitado.
Reglas:
- No inventes salario anual, tamaño de empresa ni señales de confianza.
- Si falta salario, tamaño o confianza en la oferta, no penalices ese \
aspecto en el texto.
- La explicación debe ser breve (1-3 frases) y coherente con la puntuación \
recibida.
- strengths y unmet_requirements: listas de frases cortas (pueden estar vacías).
"""

_RESPONSE_SCHEMA: dict[str, Any] = {
    "name": "offer_fit_explanation",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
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
            "explanation",
            "strengths",
            "unmet_requirements",
        ],
        "additionalProperties": False,
    },
}


class GroqFitExplainer:
    """Redacta explicaciones con la API de chat de Groq; no calcula la puntuación."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        client: Groq | None = None,
    ) -> None:
        resolved_key = api_key or os.environ.get("GROQ_API_KEY")
        if not resolved_key:
            msg = "Falta la clave del proveedor Groq en el entorno."
            raise ValueError(msg)
        resolved_model = model or os.environ.get("GROQ_MODEL")
        if not resolved_model:
            msg = "Falta el modelo Groq en el entorno."
            raise ValueError(msg)
        self._model = resolved_model
        self._client = client if client is not None else Groq(api_key=resolved_key)

    def explain(
        self,
        offer: JobOffer,
        *,
        criteria: Criteria,
        profile_text: str,
        score: int,
    ) -> FitExplanation:
        payload = {
            "domain_score": score,
            "rubric": criteria.rubric.model_dump(),
            "preferences": criteria.preferences.model_dump(mode="json"),
            "company_trust_signals": list(criteria.company_trust_signals),
            "rules": criteria.rules.model_dump(),
            "accepted_languages": list(criteria.accepted_languages),
            "profile_text": redact_contact_text(profile_text),
            "offer": redact_offer_mapping(_offer_for_prompt(offer)),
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
            temperature=0,
        )
        raw_content = completion.choices[0].message.content
        if not raw_content:
            msg = "El modelo no devolvió contenido."
            raise ValueError(msg)
        return _parse_completion(raw_content)


def _offer_for_prompt(offer: JobOffer) -> dict[str, Any]:
    return offer.model_dump(mode="json")


def _parse_completion(raw_content: str) -> FitExplanation:
    try:
        data = json.loads(raw_content)
    except json.JSONDecodeError as exc:
        msg = "La respuesta del modelo no es JSON válido."
        raise ValueError(msg) from exc
    if not isinstance(data, dict):
        msg = "La respuesta del modelo no es un objeto JSON."
        raise ValueError(msg)
    data.pop("score", None)
    try:
        explanation = _require_non_empty_string(
            data["explanation"], field="explanation"
        )
        strengths = _require_string_list(data["strengths"], field="strengths")
        unmet = _require_string_list(
            data["unmet_requirements"],
            field="unmet_requirements",
        )
    except (KeyError, TypeError, ValueError) as exc:
        msg = "La respuesta del modelo no cumple el esquema esperado."
        raise ValueError(msg) from exc
    return FitExplanation(
        explanation=explanation,
        strengths=strengths,
        unmet_requirements=unmet,
    )


def _require_non_empty_string(value: object, *, field: str) -> str:
    if not isinstance(value, str):
        msg = f"El campo {field} no es una cadena."
        raise ValueError(msg)
    cleaned = value.strip()
    if not cleaned:
        msg = f"El campo {field} está vacío."
        raise ValueError(msg)
    return cleaned


def _require_string_list(value: object, *, field: str) -> tuple[str, ...]:
    if not isinstance(value, list):
        msg = f"El campo {field} no es una lista."
        raise ValueError(msg)
    items: list[str] = []
    for index, item in enumerate(value):
        if not isinstance(item, str):
            msg = f"El campo {field}[{index}] no es una cadena."
            raise ValueError(msg)
        cleaned = item.strip()
        if cleaned:
            items.append(cleaned)
    return tuple(items)
