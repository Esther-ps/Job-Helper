from job_helper.application.cover_letter_generator import CoverLetterFitHints
from job_helper.application.generated_document_checks import validate_generated_cv_body
from job_helper.domain.job_offer import JobOffer, WorkModality

_PROFILE = """## Stack

### Dominado

- Python

### En aprendizaje

- Kubernetes

## Experiencia

APIs HTTP con Python.
"""

_CV_MODEL = """# Persona

## Perfil

- Python y APIs REST.

## Experiencia

### Backend — Acme (2020 – actualidad)

- Servicios en Python.
"""


def _offer() -> JobOffer:
    return JobOffer(
        linkedin_id="1",
        title="Backend",
        company="Acme",
        location="Madrid",
        modality=WorkModality.REMOTE,
        description="Buscamos Python.",
        salary_annual_eur=None,
        seniority="mid",
        contract_type="indefinido",
        sector="software",
        url="https://example.test/job/1",
    )


def test_cv_body_rejects_invented_skill() -> None:
    body = """## Perfil

- Domino Kubernetes en producción.

## Experiencia

### Backend — Acme (2020 – actualidad)

- Clusters Kubernetes.
"""
    valid, reason = validate_generated_cv_body(
        body,
        profile_text=_PROFILE,
        cv_model_text=_CV_MODEL,
        offer=_offer(),
        fit_hints=None,
    )
    assert not valid
    assert reason


def test_cv_body_rejects_forbidden_pii() -> None:
    body = """## Perfil

- Desarrollo en Python.

## Contacto

- Correo: secreto@correo.test
"""
    valid, _ = validate_generated_cv_body(
        body,
        profile_text=_PROFILE,
        cv_model_text=_CV_MODEL,
        offer=_offer(),
        fit_hints=None,
    )
    assert not valid


def test_cv_body_accepts_grounded_content() -> None:
    body = """## Perfil

- Experiencia en Python y APIs REST.

## Aptitudes

### Backend

- Python
"""
    valid, reason = validate_generated_cv_body(
        body,
        profile_text=_PROFILE,
        cv_model_text=_CV_MODEL,
        offer=_offer(),
        fit_hints=CoverLetterFitHints(
            explanation="",
            strengths=("Python",),
            unmet_requirements=(),
        ),
    )
    assert valid, reason
