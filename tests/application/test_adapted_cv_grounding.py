from job_helper.application.generated_document_checks import validate_generated_cv_body
from job_helper.domain.job_offer import JobOffer, WorkModality

_PROFILE = """## Stack

### Dominado

- Python

## Experiencia

Backend con APIs REST.
"""

_CV_MODEL = """# Ada

## Perfil

- Python y PostgreSQL.

## Experiencia

### Backend — Demo (2021 – actualidad)

- APIs REST.
"""


def _offer() -> JobOffer:
    return JobOffer(
        linkedin_id="9",
        title="Dev",
        company="Acme",
        location="Madrid",
        modality=WorkModality.REMOTE,
        description="Python requerido.",
        salary_annual_eur=None,
        seniority="mid",
        contract_type="indefinido",
        sector="software",
        url="https://example.test/job/9",
    )


def test_rejects_skill_absent_from_cv_model() -> None:
    body = """## Título profesional

Ingeniera Rust

## Perfil

- Amplia experiencia en Rust y sistemas distribuidos.

## Aptitudes

### Lenguajes

- Rust
"""
    valid, reason = validate_generated_cv_body(
        body,
        profile_text=_PROFILE,
        cv_model_text=_CV_MODEL,
        offer=_offer(),
        fit_hints=None,
    )
    assert not valid
    assert "respaldo" in reason.lower() or reason
