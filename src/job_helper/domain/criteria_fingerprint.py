"""Huella estable de criterios que afectan a exclusiones de ofertas."""

from __future__ import annotations

import hashlib
import json

from job_helper.domain.criteria import Criteria


def scoring_criteria_fingerprint(criteria: Criteria) -> str:
    """Huella de la rúbrica y reglas de puntuación (distinta de exclusiones)."""
    payload = json.dumps(
        {
            "rubric": criteria.rubric.model_dump(mode="json"),
            "rules": criteria.rules.model_dump(mode="json"),
            "preferences": {
                "locations": list(criteria.preferences.locations),
                "salary": criteria.preferences.salary.model_dump(mode="json"),
                "primary_modality": criteria.preferences.primary_modality.value,
                "company_size": [
                    item.model_dump(mode="json")
                    for item in criteria.preferences.company_size
                ],
            },
            "company_trust_signals": list(criteria.company_trust_signals),
            "scoring_version": 2,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return digest[:16]


def exclusion_criteria_fingerprint(criteria: Criteria) -> str:
    """Devuelve una huella que cambia cuando cambian las reglas de exclusión."""
    payload = json.dumps(
        {
            "exclusions": criteria.exclusions.model_dump(mode="json"),
            "accepted_languages": list(criteria.accepted_languages),
            "preferred_locations": list(criteria.preferences.locations),
            "minimum_salary": criteria.preferences.salary.minimum,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return digest[:16]
