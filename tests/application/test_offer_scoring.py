"""Caso de uso score_offers con fakes in-memory."""

from __future__ import annotations

import pytest

from job_helper.application.offer_score_store import OfferScoreRecord
from job_helper.application.offer_scoring import FitModelError, score_offers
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
from job_helper.domain.offer_fit import OfferFit, OfferScoreStatus, build_offer_fit
from job_helper.shared.errors import DomainError


def _criteria(*, fit_threshold: int = 70) -> Criteria:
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
            fit_threshold=fit_threshold,
        ),
        company_trust_signals=("verified_page",),
        accepted_languages=("español", "inglés"),
        preferences=Preferences(
            locations=("Madrid",),
            salary=SalaryPreference(minimum=36_000, desired=50_000),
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


def _card(linkedin_id: str, *, salary_annual_eur: int | None = None) -> JobOffer:
    return JobOffer(
        linkedin_id=linkedin_id,
        title="Backend Developer",
        company="Acme",
        location="Madrid",
        modality=WorkModality.REMOTE,
        description="Stack Python. Sin cifra salarial en la ficha.",
        salary_annual_eur=salary_annual_eur,
        seniority="mid",
        contract_type="indefinido",
        sector="software",
        url=f"https://example.test/job/{linkedin_id}",
    )


class FakeFitModel:
    def __init__(
        self,
        *,
        fits_by_id: dict[str, OfferFit] | None = None,
        error_on_id: str | None = None,
        invalid_score_on_id: str | None = None,
    ) -> None:
        self._fits_by_id = fits_by_id or {}
        self._error_on_id = error_on_id
        self._invalid_score_on_id = invalid_score_on_id
        self.calls: list[str] = []

    def score(
        self,
        offer: JobOffer,
        *,
        criteria: Criteria,
        profile_text: str,
    ) -> OfferFit:
        del criteria, profile_text
        self.calls.append(offer.linkedin_id)
        if self._error_on_id == offer.linkedin_id:
            raise RuntimeError("fallo técnico del proveedor")
        if self._invalid_score_on_id == offer.linkedin_id:
            return OfferFit(
                offer=offer,
                score=150,
                explanation="x",
                strengths=(),
                unmet_requirements=(),
                status=OfferScoreStatus.SEEN,
            )
        if offer.linkedin_id in self._fits_by_id:
            return self._fits_by_id[offer.linkedin_id]
        return OfferFit(
            offer=offer,
            score=75,
            explanation="Encaje por stack y modalidad.",
            strengths=("Python", "remoto"),
            unmet_requirements=("kubernetes",),
            status=OfferScoreStatus.SEEN,
        )


class FakeOfferScoreStore:
    def __init__(self) -> None:
        self._records: dict[str, OfferScoreRecord] = {}
        self.put_calls: list[OfferFit] = []

    def get(self, linkedin_id: str) -> OfferScoreRecord | None:
        return self._records.get(linkedin_id)

    def put(self, fit: OfferFit) -> None:
        self.put_calls.append(fit)
        self._records[fit.offer.linkedin_id] = OfferScoreRecord(
            linkedin_id=fit.offer.linkedin_id,
            status=fit.status,
            score=fit.score,
            explanation=fit.explanation,
            strengths=fit.strengths,
            unmet_requirements=fit.unmet_requirements,
        )

    def seen_ids(self) -> frozenset[str]:
        return frozenset(self._records.keys())


class FakeOfferMemory:
    def __init__(self, *, known: frozenset[str] | None = None) -> None:
        self._known: set[str] = set(known or ())
        self.remember_calls: list[OfferFit] = []

    def remember(self, fit: OfferFit) -> None:
        self.remember_calls.append(fit)
        self._known.add(fit.offer.linkedin_id)

    def known_ids(self) -> frozenset[str]:
        return frozenset(self._known)


def _run(
    *,
    offers: tuple[JobOffer, ...],
    fit_model: FakeFitModel,
    score_store: FakeOfferScoreStore,
    offer_memory: FakeOfferMemory,
    criteria: Criteria | None = None,
    profile_text: str = "perfil de prueba",
) -> tuple[OfferFit, ...]:
    return score_offers(
        offers=offers,
        criteria=criteria or _criteria(),
        profile_text=profile_text,
        fit_model=fit_model,
        score_store=score_store,
        offer_memory=offer_memory,
    )


def test_score_offers_returns_score_explanation_strengths_and_gaps() -> None:
    offer = _card("job-1")
    fit_model = FakeFitModel()
    store = FakeOfferScoreStore()
    memory = FakeOfferMemory()

    result = _run(
        offers=(offer,), fit_model=fit_model, score_store=store, offer_memory=memory
    )

    assert len(result) == 1
    fit = result[0]
    assert 0 <= fit.score <= 100
    assert fit.explanation
    assert fit.strengths == ("Python", "remoto")
    assert fit.unmet_requirements == ("kubernetes",)
    assert fit.status == OfferScoreStatus.SEEN
    assert len(store.put_calls) == 1
    assert len(memory.remember_calls) == 1


def test_missing_salary_size_trust_not_penalized() -> None:
    offer = _card("no-salary")
    model_fit = OfferFit(
        offer=offer,
        score=82,
        explanation=(
            "Buen encaje de stack y seniority; la oferta no indica salario ni tamaño."
        ),
        strengths=("Python", "remoto"),
        unmet_requirements=(),
        status=OfferScoreStatus.SEEN,
    )
    fit_model = FakeFitModel(fits_by_id={"no-salary": model_fit})
    store = FakeOfferScoreStore()
    memory = FakeOfferMemory()

    result = _run(
        offers=(offer,), fit_model=fit_model, score_store=store, offer_memory=memory
    )

    assert result[0].score == 82
    assert result[0].unmet_requirements == ()
    assert "45000" not in result[0].explanation
    assert "empleados" not in result[0].explanation.lower()


def test_persisted_ids_skipped_on_second_run() -> None:
    offer = _card("repeat")
    fit_model = FakeFitModel()
    store = FakeOfferScoreStore()
    memory = FakeOfferMemory()

    first = _run(
        offers=(offer,), fit_model=fit_model, score_store=store, offer_memory=memory
    )
    assert len(first) == 1

    second = _run(
        offers=(offer,), fit_model=fit_model, score_store=store, offer_memory=memory
    )

    assert second == ()
    assert fit_model.calls == ["repeat"]
    assert "repeat" in store.seen_ids()
    assert "repeat" in memory.known_ids()


def test_fit_model_error_not_persisted() -> None:
    offer = _card("fail")
    secret_profile = "clave-groq-NUNCA-en-error-xyz"
    fit_model = FakeFitModel(error_on_id="fail")
    store = FakeOfferScoreStore()
    memory = FakeOfferMemory()

    with pytest.raises(FitModelError) as exc_info:
        _run(
            offers=(offer,),
            fit_model=fit_model,
            score_store=store,
            offer_memory=memory,
            profile_text=secret_profile,
        )

    assert secret_profile not in exc_info.value.message
    assert store.put_calls == []
    assert memory.remember_calls == []


def test_empty_offers_does_not_call_model() -> None:
    fit_model = FakeFitModel()
    store = FakeOfferScoreStore()
    memory = FakeOfferMemory()

    result = _run(
        offers=(), fit_model=fit_model, score_store=store, offer_memory=memory
    )

    assert result == ()
    assert fit_model.calls == []


def test_already_persisted_id_skips_model() -> None:
    offer = _card("known")
    store = FakeOfferScoreStore()
    prior = build_offer_fit(
        offer=offer,
        score=60,
        explanation="pasada anterior",
        strengths=(),
        unmet_requirements=(),
        fit_threshold=70,
    )
    store.put(prior)
    fit_model = FakeFitModel()
    memory = FakeOfferMemory()

    result = _run(
        offers=(offer,), fit_model=fit_model, score_store=store, offer_memory=memory
    )

    assert result == ()
    assert fit_model.calls == []


def test_score_offers_filters_and_sorts_by_threshold() -> None:
    """Escenario 2 vía aplicación: umbral y orden descendente."""
    offers = (_card("low"), _card("high"), _card("mid"))
    fits = {
        "low": OfferFit(
            offer=offers[0],
            score=50,
            explanation="bajo",
            strengths=(),
            unmet_requirements=(),
            status=OfferScoreStatus.DISCARDED,
        ),
        "high": OfferFit(
            offer=offers[1],
            score=90,
            explanation="alto",
            strengths=(),
            unmet_requirements=(),
            status=OfferScoreStatus.SEEN,
        ),
        "mid": OfferFit(
            offer=offers[2],
            score=75,
            explanation="medio",
            strengths=(),
            unmet_requirements=(),
            status=OfferScoreStatus.SEEN,
        ),
    }
    fit_model = FakeFitModel(fits_by_id=fits)
    store = FakeOfferScoreStore()
    memory = FakeOfferMemory()

    result = _run(
        offers=offers, fit_model=fit_model, score_store=store, offer_memory=memory
    )

    assert [fit.offer.linkedin_id for fit in result] == ["high", "mid"]
    assert all(fit.score >= 70 for fit in result)


def test_invalid_model_score_raises_domain_error_without_persist() -> None:
    offer = _card("bad-score")
    fit_model = FakeFitModel(invalid_score_on_id="bad-score")
    store = FakeOfferScoreStore()
    memory = FakeOfferMemory()

    with pytest.raises(DomainError) as exc_info:
        _run(
            offers=(offer,), fit_model=fit_model, score_store=store, offer_memory=memory
        )

    assert exc_info.value.code == "offer_fit.invalid"
    assert store.put_calls == []
    assert memory.remember_calls == []
