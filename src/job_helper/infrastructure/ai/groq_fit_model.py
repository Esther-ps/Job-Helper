"""Adaptador Groq del puerto FitExplainer (única capa que importa el SDK groq)."""

from __future__ import annotations

import json
import os
from typing import Any

from groq import Groq

from job_helper.application.fit_explainer import FitExplainer, FitExplanation
from job_helper.domain.criteria import Criteria, ScoringRules
from job_helper.domain.dimension_status import OfferDimensionStatuses
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.offer_fit import OfferDimensionScores
from job_helper.domain.sensitive_text import redact_contact_text, redact_offer_mapping


def _system_prompt(*, rules: ScoringRules) -> str:
    salary_rule = (
        "Si falta salario anual en la oferta, no lo presentes como penalización; "
        "las reglas locales ya lo tratan como neutro."
        if rules.missing_salary_does_not_penalize
        else "Si falta salario anual en la oferta, la puntuación de dominio "
        "puede ser baja en esa dimensión; puedes mencionarlo si encaja con "
        "domain_score."
    )
    return (
        "Eres un asistente que explica el encaje entre ofertas de empleo y un "
        "perfil profesional.\n"
        "La puntuación 0-100 y las dimensiones ya están calculadas con reglas "
        "objetivas; no las recalcules ni las contradigas.\n"
        "Devuelve solo JSON válido según el esquema solicitado.\n"
        "Separación obligatoria de fuentes:\n"
        "- ``candidate_profile``: solo habilidades y preferencias del candidato; "
        "NUNCA son requisitos de la oferta.\n"
        "- ``job_offer``: solo lo documentado en la ficha de la oferta (título, "
        "descripción, seniority, etc.). Si un campo está vacío, no lo completes.\n"
        "- ``search_preferences``: preferencias de búsqueda del candidato; no son "
        "exigencias del puesto.\n"
        "Reglas:\n"
        "- No atribuyas a la oferta tecnologías, sectores, seniority ni requisitos "
        "que no aparezcan en ``job_offer``.\n"
        "- No derives requisitos del perfil del candidato.\n"
        "- Si la ficha de la oferta es insuficiente, dilo explícitamente y no "
        "afirmes encaje técnico o de seniority que no puedas citar desde "
        "``job_offer``.\n"
        "- Mantén coherencia con ``scoring.dimension_scores`` (p. ej. encaje "
        "técnico 0 implica que no hay coincidencias documentadas).\n"
        "- No inventes salario anual, tamaño de empresa ni señales de confianza.\n"
        f"- {salary_rule}\n"
        "- Si faltan tamaño de empresa o señales de confianza, no penalices ese "
        "aspecto en el texto.\n"
        "- La explicación debe ser breve (1-3 frases).\n"
        "- strengths: solo ventajas respaldadas por datos de la oferta o por "
        "dimensiones altas ya calculadas.\n"
        "- unmet_requirements: solo carencias respaldadas por la oferta o por "
        "dimensiones bajas evaluadas (no por suposiciones).\n"
        "- Pueden estar vacías las listas."
    )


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


def open_fit_explainer(
    *,
    api_key: str | None = None,
    model: str | None = None,
) -> FitExplainer | None:
    """Devuelve el adaptador Groq si hay clave y modelo; si no, ``None``."""
    resolved_key = api_key or os.environ.get("GROQ_API_KEY", "").strip()
    resolved_model = model or os.environ.get("GROQ_MODEL", "").strip()
    if not resolved_key or not resolved_model:
        return None
    try:
        return GroqFitExplainer(
            api_key=resolved_key,
            model=resolved_model,
        )
    except ValueError:
        return None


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
        if client is not None:
            self._client = client
            return
        try:
            self._client = Groq(api_key=resolved_key)
        except Exception as cause:
            msg = "No se pudo inicializar el cliente Groq."
            raise ValueError(msg) from cause

    def explain(
        self,
        offer: JobOffer,
        *,
        criteria: Criteria,
        profile_text: str,
        score: int,
        dimension_scores: OfferDimensionScores | None = None,
        dimension_statuses: OfferDimensionStatuses | None = None,
    ) -> FitExplanation:
        dims = dimension_scores or OfferDimensionScores(
            stack_fit=0,
            seniority=0,
            modality_and_location=0,
            salary=0,
            company_trust=0,
            company_size=0,
        )
        dim_status = dimension_statuses or OfferDimensionStatuses.all_evaluated()
        payload = {
            "scoring": {
                "domain_score": score,
                "dimension_scores": dims.model_dump(),
                "dimension_statuses": dim_status.model_dump(mode="json"),
            },
            "rubric": criteria.rubric.model_dump(),
            "search_preferences": criteria.preferences.model_dump(mode="json"),
            "company_trust_signals": list(criteria.company_trust_signals),
            "rules": criteria.rules.model_dump(),
            "accepted_languages": list(criteria.accepted_languages),
            "candidate_profile": redact_contact_text(profile_text),
            "job_offer": redact_offer_mapping(_offer_for_prompt(offer)),
        }
        user_content = json.dumps(payload, ensure_ascii=False, indent=2)
        completion = self._client.chat.completions.create(
            messages=[
                {"role": "system", "content": _system_prompt(rules=criteria.rules)},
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


_PROMPT_OFFER_FIELDS: tuple[str, ...] = (
    "title",
    "company",
    "location",
    "modality",
    "description",
    "salary_annual_eur",
    "seniority",
    "contract_type",
    "sector",
)


def _offer_for_prompt(offer: JobOffer) -> dict[str, Any]:
    """Solo campos útiles para explicar encaje; sin URL ni identificadores."""
    dumped = offer.model_dump(mode="json")
    return {field: dumped[field] for field in _PROMPT_OFFER_FIELDS}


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
