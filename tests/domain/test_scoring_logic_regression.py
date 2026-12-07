"""Regresión: encaje técnico por ámbito y seniority explícita por experiencia."""

from __future__ import annotations

from job_helper.domain.criteria import Criteria
from job_helper.domain.criteria_fingerprint import scoring_criteria_fingerprint
from job_helper.domain.dimension_status import DimensionValueStatus
from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.domain.offer_scoring import (
    dimension_seniority,
    dimension_stack_fit,
)


def _offer(
    *,
    description: str,
    title: str = "Backend Developer",
    seniority: str = "",
    sector: str = "",
) -> JobOffer:
    return JobOffer(
        linkedin_id="regression",
        title=title,
        company="Acme",
        location="Madrid",
        modality=WorkModality.REMOTE,
        description=description,
        salary_annual_eur=None,
        seniority=seniority,
        contract_type="",
        sector=sector,
        url="https://example.test/job/regression",
    )


def test_mastered_competence_scores_on_offer() -> None:
    profile = """## Stack

### Dominado

- Python
"""
    offer = _offer(description="APIs con Python.")
    assert dimension_stack_fit(offer, profile_text=profile).value == 100


def test_learning_competence_counts_with_lower_weight() -> None:
    profile = """## Stack

### Dominado

- PostgreSQL

### En aprendizaje

- Python
"""
    offer = _offer(description="Servicios en Python y PostgreSQL.")
    assert dimension_stack_fit(offer, profile_text=profile).value == 100


def test_other_sectors_do_not_dilute_tech_stack_fit() -> None:
    profile = """## Stack

Sanidad (senior) en «Dominado». Desarrollo (junior) en «En aprendizaje».

### Dominado

- TC
- RM
- PACS
- Radiología hospitalaria

### En aprendizaje

- Python
- NestJS
"""
    offer = _offer(description="Backend Python con NestJS.")
    assert dimension_stack_fit(offer, profile_text=profile).value == 100


def test_multidisciplinary_offer_averages_active_domains() -> None:
    profile = """## Stack

Sanidad (senior) en «Dominado». Desarrollo (junior) en «En aprendizaje».

### Dominado

- PACS
- Radiología

### En aprendizaje

- Python
"""
    offer = _offer(
        title="HealthTech imaging platform",
        description="Integración PACS y APIs en Python.",
        sector="salud digital",
    )
    score = dimension_stack_fit(offer, profile_text=profile).value
    assert score == 75


def test_senior_word_in_instructions_does_not_score_hundred(
    example_criteria: Criteria,
) -> None:
    profile = """## Experiencia

Tres años en APIs sin etiqueta de nivel.

## Stack

Usa `### Dominado` para lo senior en la documentación.

### Dominado

- Python

### En aprendizaje

- Go
"""
    offer = _offer(description="Python backend.", seniority="senior")
    rules = example_criteria.rules
    seniority = dimension_seniority(offer, profile_text=profile, rules=rules)
    assert seniority.value == rules.unknown_dimension_score.seniority
    assert seniority.status is DimensionValueStatus.UNKNOWN


def test_health_senior_junior_tech_evaluated_per_domain(
    example_criteria: Criteria,
) -> None:
    profile = """## Experiencia

**Sanitaria (senior):** quince años en imagen diagnóstica.

**Desarrollo de software (junior):** bootcamp y proyectos formativos.

## Stack

Sanidad (senior) en «Dominado». Desarrollo de software (junior) en «En aprendizaje».

### Dominado

- Radiología

### En aprendizaje

- Python
"""
    senior_dev = _offer(
        title="Senior Python Engineer",
        description="Python en producción.",
        seniority="senior",
    )
    junior_dev = _offer(
        title="Junior Python Developer",
        description="Python en equipo de producto.",
        seniority="junior",
    )
    rules = example_criteria.rules
    seniority_senior = dimension_seniority(
        senior_dev, profile_text=profile, rules=rules
    )
    seniority_junior = dimension_seniority(
        junior_dev, profile_text=profile, rules=rules
    )
    assert seniority_senior.value == 0
    assert seniority_senior.status is DimensionValueStatus.EVALUATED
    assert seniority_junior.value == 100
    assert seniority_junior.status is DimensionValueStatus.EVALUATED


def test_unknown_seniority_when_offer_lacks_relevant_domain(
    example_criteria: Criteria,
) -> None:
    profile = """## Experiencia

**Desarrollo (junior):** formación reciente.

## Stack

### En aprendizaje

- Python
"""
    offer = _offer(
        description="Mantenimiento COBOL en mainframe.",
        seniority="senior",
    )
    seniority = dimension_seniority(
        offer,
        profile_text=profile,
        rules=example_criteria.rules,
    )
    assert seniority.status is DimensionValueStatus.UNKNOWN


def test_scoring_fingerprint_changes_when_scoring_version_bumps(
    example_criteria: Criteria,
) -> None:
    fingerprint = scoring_criteria_fingerprint(
        example_criteria, profile_text="## Stack\n\n### En aprendizaje\n\nPython\n"
    )
    assert len(fingerprint) == 16
    assert fingerprint != ""


def test_scoring_fingerprint_differs_from_prior_scoring_version(
    example_criteria: Criteria,
) -> None:
    import hashlib
    import json

    legacy_payload = json.dumps(
        {
            "rubric": example_criteria.rubric.model_dump(mode="json"),
            "rules": example_criteria.rules.model_dump(mode="json"),
            "preferences": {
                "locations": list(example_criteria.preferences.locations),
                "salary": example_criteria.preferences.salary.model_dump(mode="json"),
                "primary_modality": example_criteria.preferences.primary_modality.value,
                "company_size": [
                    item.model_dump(mode="json")
                    for item in example_criteria.preferences.company_size
                ],
            },
            "company_trust_signals": list(example_criteria.company_trust_signals),
            "scoring_version": 2,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    legacy = hashlib.sha256(legacy_payload.encode("utf-8")).hexdigest()[:16]
    current = scoring_criteria_fingerprint(
        example_criteria, profile_text="## Stack\n\n### En aprendizaje\n\nPython\n"
    )
    assert current != legacy
