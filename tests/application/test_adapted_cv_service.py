from pathlib import Path

import pytest

from job_helper.application.adapted_cv_errors import AdaptedCvServiceError
from job_helper.application.adapted_cv_generator import (
    AdaptedCvInsufficientInfo,
    AdaptedCvText,
)
from job_helper.application.adapted_cv_service import (
    AdaptedCvRequest,
    adapted_cv_markdown,
    generate_adapted_cv,
)
from job_helper.domain.adapted_cv import (
    AdaptedCv,
    AdaptedCvContent,
    CvExperienceEntry,
    CvSkillGroup,
)
from job_helper.domain.criteria import (
    CompanySizeRange,
    Criteria,
    Exclusions,
    ExecutionLimits,
    Preferences,
    RubricWeights,
    SalaryPreference,
    ScoringRules,
    SearchCriteria,
)
from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.domain.offer_fit import (
    ExplanationFieldStatuses,
    ExplanationStatus,
    OfferDimensionScores,
    OfferFit,
    OfferScoreStatus,
)

_CV_MODEL = """# Ada Martín

## Contacto

- Correo: ada.martin.ejemplo@correo.test
- Teléfono: +34 600 000 000

## Perfil

- Desarrolladora backend con APIs REST en Python.

## Experiencia

### Desarrolladora backend — Ejemplo Software S.L. (2022 – actualidad)

- Mantenimiento de APIs REST en Python.

## Aptitudes

### Backend

- Python
- PostgreSQL

## Formación

- Grado en Ingeniería Informática — Universidad Ejemplo (2017 – 2021)

## Idiomas

- Español: nativo
"""

_PROFILE = """## Stack

### Dominado

- Python
- PostgreSQL

## Experiencia

Desarrollo de APIs REST.
"""


def _criteria() -> Criteria:
    return Criteria(
        searches=(
            SearchCriteria(
                roles=("backend",),
                locations=("Madrid",),
                modalities=(WorkModality.REMOTE,),
                posted_within="f_TPR=r86400",
            ),
        ),
        limits=ExecutionLimits(
            max_searches=3,
            max_offers_opened=30,
            max_profiles_visited=3,
            fit_threshold=70,
        ),
        company_trust_signals=(),
        accepted_languages=("español",),
        preferences=Preferences(
            locations=("Madrid",),
            salary=SalaryPreference(minimum=30_000, desired=45_000),
            primary_modality=WorkModality.REMOTE,
            company_size=(CompanySizeRange(minimum=11, maximum=50),),
        ),
        exclusions=Exclusions(
            title_words=(),
            description_words=(),
            technologies=(),
            required_languages=(),
            seniority=(),
            companies=(),
            sectors=(),
            contract_types=(),
            locations=(),
        ),
        rubric=RubricWeights(
            stack_fit=30,
            seniority=15,
            modality_and_location=15,
            salary=15,
            company_trust=15,
            company_size=10,
        ),
        rules=ScoringRules(missing_salary_does_not_penalize=True),
    )


def _fit() -> OfferFit:
    offer = JobOffer(
        linkedin_id="111",
        title="Backend Developer",
        company="Acme",
        location="Madrid",
        modality=WorkModality.REMOTE,
        description="Python y APIs REST.",
        salary_annual_eur=None,
        seniority="mid",
        contract_type="indefinido",
        sector="software",
        url="https://example.test/job/111",
    )
    return OfferFit(
        offer=offer,
        score=80,
        dimension_scores=OfferDimensionScores(
            stack_fit=80,
            seniority=80,
            modality_and_location=80,
            salary=80,
            company_trust=80,
            company_size=80,
        ),
        explanation="",
        strengths=(),
        unmet_requirements=(),
        status=OfferScoreStatus.SEEN,
        explanation_fields=ExplanationFieldStatuses.uniform(
            ExplanationStatus.NOT_EVALUATED,
        ),
    )


def _valid_content() -> AdaptedCvContent:
    return AdaptedCvContent(
        professional_title="Desarrolladora backend",
        profile_bullets=("Experiencia en APIs REST con Python.",),
        experience=(
            CvExperienceEntry(
                role="Desarrolladora backend",
                company="Ejemplo Software S.L.",
                period="2022 – actualidad",
                highlights=("Mantenimiento de APIs REST en Python.",),
            ),
        ),
        skill_groups=(
            CvSkillGroup(
                category="Backend",
                skills=("Python", "PostgreSQL"),
            ),
        ),
        education=(
            "Grado en Ingeniería Informática — Universidad Ejemplo (2017 – 2021)",
        ),
        languages=("Español: nativo",),
    )


class _TrackingGenerator:
    def __init__(self, outcome: AdaptedCvText | AdaptedCvInsufficientInfo) -> None:
        self._outcome = outcome
        self.calls = 0

    def generate(self, offer, **kwargs) -> AdaptedCvText | AdaptedCvInsufficientInfo:
        self.calls += 1
        return self._outcome


class _RaisingGenerator:
    def generate(self, offer, **kwargs) -> AdaptedCvText:
        raise ValueError("json inválido")


def test_missing_cv_model_does_not_call_generator() -> None:
    generator = _TrackingGenerator(AdaptedCvText(content=_valid_content()))
    outcome = generate_adapted_cv(
        AdaptedCvRequest(
            fit=_fit(),
            criteria=_criteria(),
            profile_text=_PROFILE,
            cv_model_text="# Solo nombre\n\n## Contacto\n\n- Correo: x@y.test\n",
        ),
        generator=generator,
    )
    assert isinstance(outcome, AdaptedCvInsufficientInfo)
    assert generator.calls == 0


def test_empty_cv_returns_insufficient() -> None:
    generator = _TrackingGenerator(AdaptedCvText(content=_valid_content()))
    outcome = generate_adapted_cv(
        AdaptedCvRequest(
            fit=_fit(),
            criteria=_criteria(),
            profile_text=_PROFILE,
            cv_model_text="",
        ),
        generator=generator,
    )
    assert isinstance(outcome, AdaptedCvInsufficientInfo)
    assert generator.calls == 0


def test_merges_local_contact_into_markdown() -> None:
    outcome = generate_adapted_cv(
        AdaptedCvRequest(
            fit=_fit(),
            criteria=_criteria(),
            profile_text=_PROFILE,
            cv_model_text=_CV_MODEL,
        ),
        generator=_TrackingGenerator(AdaptedCvText(content=_valid_content())),
    )
    assert isinstance(outcome, AdaptedCv)
    md = adapted_cv_markdown(outcome)
    assert "ada.martin.ejemplo@correo.test" in md
    assert "+34 600 000 000" in md
    assert "Ada Martín" in md


def test_invalid_generation_raises_service_error() -> None:
    with pytest.raises(AdaptedCvServiceError, match="proveedor"):
        generate_adapted_cv(
            AdaptedCvRequest(
                fit=_fit(),
                criteria=_criteria(),
                profile_text=_PROFILE,
                cv_model_text=_CV_MODEL,
            ),
            generator=_RaisingGenerator(),
        )


def test_rejects_ungrounded_generator_output() -> None:
    bad = AdaptedCvContent(
        professional_title="Experto en Rust",
        profile_bullets=("Dominio Rust y Zig.",),
        experience=(),
        skill_groups=(CvSkillGroup(category="Lenguajes", skills=("Rust",)),),
        education=(),
        languages=(),
    )
    with pytest.raises(AdaptedCvServiceError, match="validación"):
        generate_adapted_cv(
            AdaptedCvRequest(
                fit=_fit(),
                criteria=_criteria(),
                profile_text=_PROFILE,
                cv_model_text=_CV_MODEL,
            ),
            generator=_TrackingGenerator(AdaptedCvText(content=bad)),
        )


def test_default_photo_path_under_project_root(tmp_path: Path) -> None:
    from job_helper.application.adapted_cv_service import default_cv_photo_path

    assert default_cv_photo_path(tmp_path) == tmp_path / "cv-photo.jpg"
