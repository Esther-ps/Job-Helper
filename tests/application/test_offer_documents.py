from pathlib import Path
from unittest.mock import patch

from job_helper.application.adapted_cv_errors import AdaptedCvServiceError
from job_helper.application.adapted_cv_generator import AdaptedCvText
from job_helper.application.cover_letter_errors import CoverLetterServiceError
from job_helper.application.cover_letter_generator import (
    CoverLetterInsufficientInfo,
    CoverLetterText,
)
from job_helper.application.offer_document_export import (
    default_cover_letter_path,
    default_cv_markdown_path,
    default_cv_pdf_path,
)
from job_helper.application.offer_documents import generate_offer_documents
from job_helper.domain.adapted_cv import (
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

## Perfil

- Python y APIs REST.

## Experiencia

### Backend — Demo (2022 – actualidad)

- Servicios en Python.

## Aptitudes

### Backend

- Python
"""

_PROFILE = """## Stack

### Dominado

- Python
"""

_TEMPLATE = "plantilla"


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
            locations=(),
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


def _fit(linkedin_id: str, score: int) -> OfferFit:
    offer = JobOffer(
        linkedin_id=linkedin_id,
        title="Backend Developer",
        company="Acme",
        location="Madrid",
        modality=WorkModality.REMOTE,
        description="Python y APIs REST.",
        salary_annual_eur=None,
        seniority="mid",
        contract_type="indefinido",
        sector="software",
        url=f"https://example.test/job/{linkedin_id}",
    )
    return OfferFit(
        offer=offer,
        score=score,
        dimension_scores=OfferDimensionScores(
            stack_fit=score,
            seniority=score,
            modality_and_location=score,
            salary=score,
            company_trust=score,
            company_size=score,
        ),
        explanation="",
        strengths=(),
        unmet_requirements=(),
        status=OfferScoreStatus.SEEN,
        explanation_fields=ExplanationFieldStatuses.uniform(
            ExplanationStatus.NOT_EVALUATED,
        ),
    )


def _cv_content() -> AdaptedCvContent:
    return AdaptedCvContent(
        professional_title="Desarrolladora backend",
        profile_bullets=("Python y APIs REST.",),
        experience=(
            CvExperienceEntry(
                role="Backend",
                company="Demo",
                period="2022 – actualidad",
                highlights=("Servicios en Python.",),
            ),
        ),
        skill_groups=(CvSkillGroup(category="Backend", skills=("Python",)),),
        education=(),
        languages=(),
    )


def _letter() -> str:
    return """**Asunto: Candidatura para Backend Developer**

Estimado equipo:

Me interesa el puesto con Python.

Atentamente.
"""


class _CoverLetterGen:
    def __init__(self, *, fail_for: set[str] | None = None) -> None:
        self._fail_for = fail_for or set()

    def generate(self, offer, **kwargs) -> CoverLetterText:
        if offer.linkedin_id in self._fail_for:
            raise CoverLetterServiceError("fallo simulado carta")
        return CoverLetterText(markdown=_letter())


class _AdaptedCvGen:
    def __init__(self, *, fail_for: set[str] | None = None) -> None:
        self._fail_for = fail_for or set()

    def generate(self, offer, **kwargs) -> AdaptedCvText:
        if offer.linkedin_id in self._fail_for:
            raise AdaptedCvServiceError("fallo simulado cv")
        return AdaptedCvText(content=_cv_content())


def test_writes_markdown_under_data_offers_id(tmp_path: Path) -> None:
    data_dir = tmp_path / "notebook-prueba"
    fits = (_fit("job-a", 80), _fit("below", 50))
    results = generate_offer_documents(
        fits,
        fit_threshold=70,
        criteria=_criteria(),
        profile_text=_PROFILE,
        cv_model_text=_CV_MODEL,
        cover_letter_template=_TEMPLATE,
        data_dir=data_dir,
        cover_letter_generator=_CoverLetterGen(),
        adapted_cv_generator=_AdaptedCvGen(),
        allow_overwrite=True,
    )
    assert len(results) == 1
    row = results[0]
    cl_path = default_cover_letter_path(data_dir, "job-a")
    cv_path = default_cv_markdown_path(data_dir, "job-a")
    assert row.cover_letter_path == cl_path
    assert row.cv_path == cv_path
    assert cl_path.is_file()
    assert cv_path.is_file()
    assert "Python" in cv_path.read_text(encoding="utf-8")


class _FailingCvPdfRenderer:
    def render(self, cv, *, photo_path=None, output_language: str) -> bytes:
        del output_language
        raise RuntimeError("fallo simulado pdf")


def test_pdf_failure_keeps_cv_markdown(tmp_path: Path) -> None:
    data_dir = tmp_path
    pdf_path = default_cv_pdf_path(data_dir, "job-pdf")
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    pdf_path.write_bytes(b"%PDF-stale")
    results = generate_offer_documents(
        (_fit("job-pdf", 80),),
        fit_threshold=70,
        criteria=_criteria(),
        profile_text=_PROFILE,
        cv_model_text=_CV_MODEL,
        cover_letter_template=_TEMPLATE,
        data_dir=data_dir,
        cover_letter_generator=_CoverLetterGen(),
        adapted_cv_generator=_AdaptedCvGen(),
        cv_pdf_renderer=_FailingCvPdfRenderer(),
        allow_overwrite=True,
    )
    row = results[0]
    cv_path = default_cv_markdown_path(data_dir, "job-pdf")
    pdf_path = default_cv_pdf_path(data_dir, "job-pdf")
    assert row.cv_path == cv_path
    assert cv_path.is_file()
    assert row.cv_pdf_error and "PDF" in row.cv_pdf_error
    assert row.cv_pdf_path is None
    assert row.cv_pdf_preserved_stale
    assert pdf_path.is_file()
    assert pdf_path.read_bytes() == b"%PDF-stale"


def test_one_offer_failure_does_not_stop_batch(tmp_path: Path) -> None:
    data_dir = tmp_path
    fits = (_fit("first", 80), _fit("second", 85))
    results = generate_offer_documents(
        fits,
        fit_threshold=70,
        criteria=_criteria(),
        profile_text=_PROFILE,
        cv_model_text=_CV_MODEL,
        cover_letter_template=_TEMPLATE,
        data_dir=data_dir,
        cover_letter_generator=_CoverLetterGen(fail_for={"first"}),
        adapted_cv_generator=_AdaptedCvGen(),
        allow_overwrite=True,
    )
    assert len(results) == 2
    assert results[0].cover_letter_error
    assert results[0].cv_path is not None
    assert results[1].cover_letter_path is not None
    assert results[1].cv_path is not None


def test_missing_cv_model_skips_generator(tmp_path: Path) -> None:
    data_dir = tmp_path
    tracker = _AdaptedCvGen()
    results = generate_offer_documents(
        (_fit("only", 80),),
        fit_threshold=70,
        criteria=_criteria(),
        profile_text=_PROFILE,
        cv_model_text=None,
        cover_letter_template=_TEMPLATE,
        data_dir=data_dir,
        cover_letter_generator=_CoverLetterGen(),
        adapted_cv_generator=tracker,
        allow_overwrite=True,
    )
    assert results[0].cv_missing_model
    assert results[0].cv_path is None
    assert results[0].cover_letter_path is not None


def test_groq_unavailable_sets_errors_without_calling_providers(tmp_path: Path) -> None:
    data_dir = tmp_path
    results = generate_offer_documents(
        (_fit("x", 80),),
        fit_threshold=70,
        criteria=_criteria(),
        profile_text=_PROFILE,
        cv_model_text=_CV_MODEL,
        cover_letter_template=_TEMPLATE,
        data_dir=data_dir,
        cover_letter_generator=None,
        adapted_cv_generator=None,
        allow_overwrite=True,
    )
    row = results[0]
    assert row.cover_letter_path is None
    assert row.cv_path is None
    assert row.cover_letter_error and "Groq" in row.cover_letter_error
    assert row.cv_error and "Groq" in row.cv_error


def test_does_not_call_score_store(tmp_path: Path) -> None:
    data_dir = tmp_path
    with patch("job_helper.application.offer_scoring.score_offers") as score_mock:
        with patch(
            "job_helper.infrastructure.storage.offer_score_sqlite.SqliteOfferScoreStore.put",
        ) as put_mock:
            generate_offer_documents(
                (_fit("z", 80),),
                fit_threshold=70,
                criteria=_criteria(),
                profile_text=_PROFILE,
                cv_model_text=_CV_MODEL,
                cover_letter_template=_TEMPLATE,
                data_dir=data_dir,
                cover_letter_generator=_CoverLetterGen(),
                adapted_cv_generator=_AdaptedCvGen(),
                allow_overwrite=True,
            )
    score_mock.assert_not_called()
    put_mock.assert_not_called()


def test_skips_groq_when_cover_letter_exists_without_overwrite(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path
    offer_id = "keep-cl"
    cl_path = default_cover_letter_path(data_dir, offer_id)
    cl_path.parent.mkdir(parents=True, exist_ok=True)
    cl_path.write_text("carta previa", encoding="utf-8")

    class _ShouldNotRunCover:
        def generate(self, offer, **kwargs):
            raise AssertionError("no debería llamar a Groq para la carta")

    results = generate_offer_documents(
        (_fit(offer_id, 80),),
        fit_threshold=70,
        criteria=_criteria(),
        profile_text=_PROFILE,
        cv_model_text=_CV_MODEL,
        cover_letter_template=_TEMPLATE,
        data_dir=data_dir,
        cover_letter_generator=_ShouldNotRunCover(),
        adapted_cv_generator=_AdaptedCvGen(),
        allow_overwrite=False,
    )
    row = results[0]
    assert row.cover_letter_preserved
    assert row.cover_letter_path is None
    assert row.cover_letter_error is None
    assert cl_path.read_text(encoding="utf-8") == "carta previa"
    assert default_cv_markdown_path(data_dir, offer_id).is_file()


def test_pdf_overwrite_denied_preserves_existing_pdf(tmp_path: Path) -> None:
    data_dir = tmp_path
    offer_id = "pdf-keep"
    pdf_path = default_cv_pdf_path(data_dir, offer_id)
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    pdf_path.write_bytes(b"%PDF-old")

    class _PdfRenderer:
        def render(self, cv, *, photo_path=None, output_language: str) -> bytes:
            return b"%PDF-new"

    results = generate_offer_documents(
        (_fit(offer_id, 80),),
        fit_threshold=70,
        criteria=_criteria(),
        profile_text=_PROFILE,
        cv_model_text=_CV_MODEL,
        cover_letter_template=_TEMPLATE,
        data_dir=data_dir,
        cover_letter_generator=_CoverLetterGen(),
        adapted_cv_generator=_AdaptedCvGen(),
        cv_pdf_renderer=_PdfRenderer(),
        allow_overwrite=False,
    )
    row = results[0]
    assert row.cv_path is not None
    assert row.cv_pdf_path is None
    assert row.cv_pdf_preserved_stale
    assert row.cv_pdf_error and "sobrescritura" in row.cv_pdf_error.lower()
    assert pdf_path.read_bytes() == b"%PDF-old"


def test_insufficient_cover_letter_does_not_write_file(tmp_path: Path) -> None:
    data_dir = tmp_path

    class _InsufficientCover:
        def generate(self, offer, **kwargs) -> CoverLetterInsufficientInfo:
            return CoverLetterInsufficientInfo(message="Faltan datos.")

    results = generate_offer_documents(
        (_fit("ins", 80),),
        fit_threshold=70,
        criteria=_criteria(),
        profile_text=_PROFILE,
        cv_model_text=_CV_MODEL,
        cover_letter_template=_TEMPLATE,
        data_dir=data_dir,
        cover_letter_generator=_InsufficientCover(),
        adapted_cv_generator=_AdaptedCvGen(),
        allow_overwrite=True,
    )
    assert results[0].cover_letter_insufficient
    assert not default_cover_letter_path(data_dir, "ins").exists()
    assert default_cv_markdown_path(data_dir, "ins").is_file()
