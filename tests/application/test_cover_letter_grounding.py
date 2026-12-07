from job_helper.application.cover_letter_generator import CoverLetterFitHints
from job_helper.application.cover_letter_grounding import (
    validate_cover_letter_grounding,
)
from job_helper.domain.job_offer import JobOffer, WorkModality

_PROFILE = """## Stack

### Dominado

- Python

### En aprendizaje

- Kubernetes

## Experiencia

**Backend (mid):** APIs HTTP.
"""

_ENGLISH = """**Subject: Application for Backend Developer**

Dear hiring team:

I have solid experience in Kubernetes and Python.

Sincerely.
"""

_SPANISH_OK = """**Asunto: Candidatura**

Estimado equipo:

Dominio Python y estoy en aprendizaje con Kubernetes.

Atentamente.
"""


def _offer(**kwargs) -> JobOffer:
    defaults = dict(
        linkedin_id="1",
        title="Dev",
        company="Acme",
        location="Madrid",
        modality=WorkModality.REMOTE,
        description="Buscamos Python. Requisito: Kubernetes.",
        salary_annual_eur=None,
        seniority="mid",
        contract_type="indefinido",
        sector="software",
        url="https://example.test/job/1",
    )
    defaults.update(kwargs)
    return JobOffer(**defaults)


def test_grounding_rejects_learning_as_mastered() -> None:
    ok, _ = validate_cover_letter_grounding(
        _ENGLISH,
        profile_text=_PROFILE,
        offer=_offer(),
        fit_hints=None,
    )
    assert not ok


def test_grounding_accepts_learning_qualifier() -> None:
    ok, reason = validate_cover_letter_grounding(
        _SPANISH_OK,
        profile_text=_PROFILE,
        offer=_offer(),
        fit_hints=None,
    )
    assert ok, reason


def test_grounding_accepts_common_offer_wording() -> None:
    letter = """**Asunto: Candidatura**

Estimado equipo:

Me interesa esta oferta remota en Madrid. Tengo experiencia en Python
y valoro el trabajo en equipo y la comunicación con stakeholders.

Atentamente.
"""
    ok, reason = validate_cover_letter_grounding(
        letter,
        profile_text=_PROFILE,
        offer=_offer(description="Remote role, teamwork, Python, Madrid office."),
        fit_hints=None,
    )
    assert ok, reason


_NURSE_PROFILE = """## Experiencia

Enfermera en urgencias, 8 años en hospital público.

## Formación

Grado en Enfermería.

## Competencias

- RCP avanzada
"""


def test_grounding_accepts_realistic_nursing_letter() -> None:
    letter = """**Asunto: Candidatura para enfermera de urgencias**

Estimado equipo de selección:

Soy enfermera con 8 años de experiencia en urgencias y formación
con un grado en Enfermería. Domino RCP avanzada y la atención a pacientes críticos.

Atentamente.
"""
    ok, reason = validate_cover_letter_grounding(
        letter,
        profile_text=_NURSE_PROFILE,
        offer=_offer(
            title="Enfermera urgencias",
            description=(
                "Grado en Enfermería, experiencia en urgencias "
                "y equipo multidisciplinar."
            ),
            sector="salud",
        ),
        fit_hints=None,
    )
    assert ok, reason


def test_grounding_rejects_unmet_claimed_as_met() -> None:
    letter = """**Asunto: Candidatura**

Estimado equipo:

Tengo experiencia en Terraform y domino Python.

Atentamente.
"""
    hints = CoverLetterFitHints(
        explanation="",
        strengths=(),
        unmet_requirements=("Terraform",),
    )
    ok, _ = validate_cover_letter_grounding(
        letter,
        profile_text=_PROFILE,
        offer=_offer(description="Terraform required"),
        fit_hints=hints,
    )
    assert not ok
