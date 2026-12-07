from job_helper.application.cover_letter_generator import (
    CoverLetterInsufficientInfo,
    CoverLetterText,
)
from job_helper.application.cover_letter_service import (
    CoverLetterRequest,
    generate_cover_letter,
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


class _StubGenerator:
    def __init__(self, outcome: CoverLetterText | CoverLetterInsufficientInfo) -> None:
        self._outcome = outcome

    def generate(
        self, offer, **kwargs
    ) -> CoverLetterText | CoverLetterInsufficientInfo:
        assert "candidate@secret.test" not in kwargs["profile_for_prompt"]
        return self._outcome


def test_generate_returns_validated_letter() -> None:
    letter = """**Asunto: Candidatura para el puesto de Backend Developer**

Estimado equipo de selección de Acme:

Me gustaría presentar mi candidatura.

Atentamente.
"""
    outcome = generate_cover_letter(
        CoverLetterRequest(
            fit=_fit(),
            criteria=_criteria(),
            profile_text="## Resumen\n\nNombre secreto.\n\n## Stack\n\n- Python\n",
            template_reference="plantilla",
        ),
        generator=_StubGenerator(CoverLetterText(markdown=letter)),
    )
    assert isinstance(outcome, CoverLetterText)
    assert "Backend" in outcome.markdown


def test_generate_sanitizes_insufficient_info_message() -> None:
    outcome = generate_cover_letter(
        CoverLetterRequest(
            fit=_fit(),
            criteria=_criteria(),
            profile_text="## Stack\n\n- Python\n",
            template_reference="plantilla",
        ),
        generator=_StubGenerator(
            CoverLetterInsufficientInfo(message="<b>falta</b> información"),
        ),
    )
    assert isinstance(outcome, CoverLetterInsufficientInfo)
    assert "<b>" not in outcome.message


def test_generate_propagates_insufficient_info() -> None:
    outcome = generate_cover_letter(
        CoverLetterRequest(
            fit=_fit(),
            criteria=_criteria(),
            profile_text="## Stack\n\n- Python\n",
            template_reference="plantilla",
        ),
        generator=_StubGenerator(
            CoverLetterInsufficientInfo(message="Faltan datos en la oferta."),
        ),
    )
    assert isinstance(outcome, CoverLetterInsufficientInfo)
