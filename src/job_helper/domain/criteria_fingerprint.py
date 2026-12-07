"""Huella estable de criterios que afectan a exclusiones y puntuación."""

from __future__ import annotations

import hashlib
import json

from job_helper.domain.criteria import Criteria
from job_helper.domain.profile_seniority import parse_domain_seniority_levels
from job_helper.domain.profile_stack import parse_stack_domains_for_scoring


def profile_scoring_fingerprint(profile_text: str) -> dict[str, object]:
    """Resumen canónico del perfil que altera la puntuación determinista."""
    domains = parse_stack_domains_for_scoring(profile_text)
    levels = parse_domain_seniority_levels(profile_text)
    return {
        "domains": [
            {
                "name": domain.name,
                "mastered": list(domain.mastered),
                "learning": list(domain.learning),
            }
            for domain in domains
        ],
        "levels": {key: levels[key] for key in sorted(levels)},
    }


def scoring_criteria_fingerprint(
    criteria: Criteria,
    *,
    profile_text: str,
) -> str:
    """Huella de reglas, preferencias de puntuación y perfil profesional relevante."""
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
            "profile": profile_scoring_fingerprint(profile_text),
            "scoring_version": 4,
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
