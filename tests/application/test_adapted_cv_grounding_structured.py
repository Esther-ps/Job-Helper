from job_helper.application.adapted_cv_grounding import validate_adapted_cv_content
from job_helper.domain.adapted_cv import (
    AdaptedCvContent,
    CvExperienceEntry,
    CvSkillGroup,
)

_CV_MODEL = """# Ada

## Perfil

- Python.

## Experiencia

### Backend — Demo S.L. (2022 – actualidad)

- APIs.

### Prácticas — Centro Demo (2021)

- Scripts.

## Formación

- Grado en Informática — Universidad Ejemplo (2017 – 2021)
"""


def _valid_content() -> AdaptedCvContent:
    return AdaptedCvContent(
        professional_title="Backend",
        profile_bullets=("Python.",),
        experience=(
            CvExperienceEntry(
                role="Backend",
                company="Demo S.L.",
                period="2022 – actualidad",
                highlights=("APIs.",),
            ),
            CvExperienceEntry(
                role="Prácticas",
                company="Centro Demo",
                period="2021",
                highlights=("Scripts.",),
            ),
        ),
        skill_groups=(CvSkillGroup(category="Backend", skills=("Python",)),),
        education=("Grado en Informática — Universidad Ejemplo (2017 – 2021)",),
        languages=(),
    )


def test_accepts_grounded_structured_cv() -> None:
    ok, reason = validate_adapted_cv_content(
        _valid_content(),
        cv_model_text=_CV_MODEL,
        profile_text="## Stack\n\n- Python\n",
        candidate_full_name="Ada",
    )
    assert ok, reason


def test_rejects_invented_company() -> None:
    bad = AdaptedCvContent(
        professional_title="Backend",
        profile_bullets=("Python.",),
        experience=(
            CvExperienceEntry(
                role="Staff",
                company="Google Inc.",
                period="2020",
                highlights=("Cloud.",),
            ),
        ),
        skill_groups=(),
        education=(),
        languages=(),
    )
    ok, reason = validate_adapted_cv_content(
        bad,
        cv_model_text=_CV_MODEL,
        profile_text="## Stack\n\n- Python\n",
        candidate_full_name="Ada",
    )
    assert not ok
    assert "Google" in reason or "modelo" in reason.lower()


def test_rejects_wrong_chronology() -> None:
    bad = AdaptedCvContent(
        professional_title="Backend",
        profile_bullets=("Python.",),
        experience=(
            CvExperienceEntry(
                role="Backend",
                company="Demo S.L.",
                period="2018 – 2019",
                highlights=("APIs.",),
            ),
            CvExperienceEntry(
                role="Prácticas",
                company="Centro Demo",
                period="2022 – actualidad",
                highlights=("Scripts.",),
            ),
        ),
        skill_groups=(),
        education=(),
        languages=(),
    )
    ok, reason = validate_adapted_cv_content(
        bad,
        cv_model_text=_CV_MODEL,
        profile_text="## Stack\n\n- Python\n",
        candidate_full_name="Ada",
    )
    assert not ok
    assert "cronológico" in reason.lower()


def test_accepts_synonymous_role_when_company_and_period_match() -> None:
    content = AdaptedCvContent(
        professional_title="Backend Developer",
        profile_bullets=("Python.",),
        experience=(
            CvExperienceEntry(
                role="Backend Developer",
                company="Demo S.L.",
                period="2022 – actualidad",
                highlights=("APIs.",),
            ),
        ),
        skill_groups=(CvSkillGroup(category="Backend", skills=("Python",)),),
        education=("Grado en Informática — Universidad Ejemplo (2017 – 2021)",),
        languages=(),
    )
    ok, reason = validate_adapted_cv_content(
        content,
        cv_model_text=_CV_MODEL,
        profile_text="## Stack\n\n- Python\n",
        candidate_full_name="Ada",
    )
    assert ok, reason


_CV_MODEL_LANGUAGES = """# Ada

## Perfil

- Python.

## Experiencia

### Backend — Demo S.L. (2022 – actualidad)

- APIs.

## Idiomas

- Español: nativo
- Inglés: B2 (lectura y conversación profesional)
"""


def test_accepts_english_labels_for_model_languages() -> None:
    content = AdaptedCvContent(
        professional_title="Backend",
        profile_bullets=("Python.",),
        experience=(
            CvExperienceEntry(
                role="Backend",
                company="Demo S.L.",
                period="2022 – actualidad",
                highlights=("APIs.",),
            ),
        ),
        skill_groups=(),
        education=(),
        languages=(
            "Spanish: native",
            "English: B2",
        ),
    )
    ok, reason = validate_adapted_cv_content(
        content,
        cv_model_text=_CV_MODEL_LANGUAGES,
        profile_text="## Stack\n\n- Python\n",
        candidate_full_name="Ada",
    )
    assert ok, reason


def test_rejects_language_not_in_model() -> None:
    content = AdaptedCvContent(
        professional_title="Backend",
        profile_bullets=("Python.",),
        experience=(
            CvExperienceEntry(
                role="Backend",
                company="Demo S.L.",
                period="2022 – actualidad",
                highlights=("APIs.",),
            ),
        ),
        skill_groups=(),
        education=(),
        languages=("French: B2",),
    )
    ok, reason = validate_adapted_cv_content(
        content,
        cv_model_text=_CV_MODEL_LANGUAGES,
        profile_text="## Stack\n\n- Python\n",
        candidate_full_name="Ada",
    )
    assert not ok
    assert "idioma" in reason.lower()


def test_rejects_education_listed_as_experience() -> None:
    bad = AdaptedCvContent(
        professional_title="Backend",
        profile_bullets=("Python.",),
        experience=(
            CvExperienceEntry(
                role="Estudiante",
                company="Universidad Ejemplo",
                period="2017 – 2021",
                highlights=("Grado.",),
            ),
        ),
        skill_groups=(),
        education=(),
        languages=(),
    )
    ok, reason = validate_adapted_cv_content(
        bad,
        cv_model_text=_CV_MODEL,
        profile_text="## Stack\n\n- Python\n",
        candidate_full_name="Ada",
    )
    assert not ok
