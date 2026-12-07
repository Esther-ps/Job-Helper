"""Caso de uso score_offers con fakes in-memory."""

from __future__ import annotations

import pytest
from tests.uniform_dimension_scores import uniform_dimension_scores

from job_helper.application.fit_explainer import FitExplanation
from job_helper.application.offer_score_store import OfferScoreRecord
from job_helper.application.offer_scoring import OfferScoreStoreError, score_offers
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
    ExplanationStatus,
    OfferScoreStatus,
    build_offer_fit,
)
from job_helper.domain.offer_scoring import score_offer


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


_PROFILE_GOOD = """## Stack

### En aprendizaje

Python

## Experiencia

**Backend (mid):** varios años en APIs remotas.
"""


def _card(
    linkedin_id: str,
    *,
    location: str = "Madrid",
    modality: WorkModality = WorkModality.REMOTE,
    description: str = "Stack Python.",
    seniority: str = "mid",
    salary_annual_eur: int | None = None,
) -> JobOffer:
    return JobOffer(
        linkedin_id=linkedin_id,
        title="Backend Developer",
        company="Acme",
        location=location,
        modality=modality,
        description=description,
        salary_annual_eur=salary_annual_eur,
        seniority=seniority,
        contract_type="indefinido",
        sector="software",
        url=f"https://example.test/job/{linkedin_id}",
    )


class FakeFitExplainer:
    def __init__(
        self,
        *,
        error_on_id: str | None = None,
        explanation: str = "Encaje por stack y modalidad.",
        strengths: tuple[str, ...] = ("Python", "remoto"),
        unmet: tuple[str, ...] = ("kubernetes",),
    ) -> None:
        self._error_on_id = error_on_id
        self._explanation = explanation
        self._strengths = strengths
        self._unmet = unmet
        self.calls: list[tuple[str, int]] = []

    def explain(
        self,
        offer: JobOffer,
        *,
        criteria: Criteria,
        profile_text: str,
        score: int,
        dimension_scores=None,
        dimension_statuses=None,
    ) -> FitExplanation:
        del criteria, profile_text, dimension_scores, dimension_statuses
        self.calls.append((offer.linkedin_id, score))
        if self._error_on_id == offer.linkedin_id:
            raise RuntimeError("fallo técnico del explicador")
        return FitExplanation(
            explanation=self._explanation,
            strengths=self._strengths,
            unmet_requirements=self._unmet,
        )


class FakeOfferScoreStore:
    def __init__(
        self,
        *,
        fail_put_on: str | None = None,
        fail_seen_ids: bool = False,
    ) -> None:
        self._records: dict[str, OfferScoreRecord] = {}
        self._exclusions: dict[str, str] = {}
        self.put_calls: list[str] = []
        self._fail_put_on = fail_put_on
        self._fail_seen_ids = fail_seen_ids

    def get(self, linkedin_id: str) -> OfferScoreRecord | None:
        return self._records.get(linkedin_id)

    def put(self, fit) -> None:
        if self._fail_put_on == fit.offer.linkedin_id:
            raise RuntimeError("fallo al persistir")
        self.put_calls.append(fit.offer.linkedin_id)
        self._records[fit.offer.linkedin_id] = OfferScoreRecord(
            linkedin_id=fit.offer.linkedin_id,
            status=fit.status,
            score=fit.score,
            dimension_scores=fit.dimension_scores,
            explanation=fit.explanation,
            strengths=fit.strengths,
            unmet_requirements=fit.unmet_requirements,
            explanation_status=fit.explanation_status,
            dimension_statuses=fit.dimension_statuses,
            scoring_reliability=fit.scoring_reliability,
            scoring_fingerprint=fit.scoring_fingerprint,
        )

    def record_exclusion(
        self,
        linkedin_id: str,
        *,
        criteria_fingerprint: str,
    ) -> None:
        if linkedin_id in self._records and self._records[linkedin_id].status in {
            OfferScoreStatus.SEEN,
            OfferScoreStatus.DISCARDED,
        }:
            return
        self._exclusions[linkedin_id] = criteria_fingerprint
        self._records[linkedin_id] = OfferScoreRecord(
            linkedin_id=linkedin_id,
            status=OfferScoreStatus.EXCLUDED,
            score=0,
            dimension_scores=uniform_dimension_scores(),
            explanation="",
            strengths=(),
            unmet_requirements=(),
            explanation_status=ExplanationStatus.NOT_EVALUATED,
            criteria_fingerprint=criteria_fingerprint,
        )

    def collection_skip_plan(
        self,
        *,
        criteria_fingerprint: str,
        scoring_fingerprint: str = "",
    ):
        from job_helper.application.collection_skip import CollectionSkipPlan

        excluded = {
            linkedin_id
            for linkedin_id, fingerprint in self._exclusions.items()
            if fingerprint == criteria_fingerprint
        }
        scored = self.scored_ids_for_fingerprint(scoring_fingerprint)
        return CollectionSkipPlan(
            scored=scored,
            excluded=frozenset(excluded),
        )

    def put_all(self, fits: tuple, *, recovery=None) -> None:
        del recovery
        snapshot = dict(self._records)
        calls_before = list(self.put_calls)
        try:
            for fit in fits:
                self.put(fit)
        except Exception:
            self._records = snapshot
            self.put_calls = calls_before
            raise

    def load_recovery_snapshot(self):
        return None

    def seen_ids(self) -> frozenset[str]:
        if self._fail_seen_ids:
            raise RuntimeError("fallo al leer ids")
        return frozenset(
            linkedin_id
            for linkedin_id, record in self._records.items()
            if record.status in {OfferScoreStatus.SEEN, OfferScoreStatus.DISCARDED}
        )

    def scored_ids_for_fingerprint(self, scoring_fingerprint: str) -> frozenset[str]:
        if self._fail_seen_ids:
            raise RuntimeError("fallo al leer ids")
        return frozenset(
            linkedin_id
            for linkedin_id, record in self._records.items()
            if record.status in {OfferScoreStatus.SEEN, OfferScoreStatus.DISCARDED}
            and record.scoring_fingerprint == scoring_fingerprint
        )


class FakeOfferMemory:
    def __init__(
        self,
        *,
        known: frozenset[str] | None = None,
        fail_on_remember: bool = False,
    ) -> None:
        self._known: set[str] = set(known or ())
        self.remember_calls: list[str] = []
        self._fail_on_remember = fail_on_remember

    def remember(self, fit) -> None:
        if self._fail_on_remember:
            raise RuntimeError("mem0 no disponible")
        self.remember_calls.append(fit.offer.linkedin_id)
        self._known.add(fit.offer.linkedin_id)

    def known_ids(self) -> frozenset[str]:
        return frozenset(self._known)


def _run(
    *,
    offers: tuple[JobOffer, ...],
    score_store: FakeOfferScoreStore,
    offer_memory: FakeOfferMemory,
    criteria: Criteria | None = None,
    profile_text: str = _PROFILE_GOOD,
    fit_explainer: FakeFitExplainer | None = None,
):
    return score_offers(
        offers=offers,
        criteria=criteria or _criteria(),
        profile_text=profile_text,
        score_store=score_store,
        offer_memory=offer_memory,
        fit_explainer=fit_explainer,
    ).above_threshold


def test_score_offers_returns_score_explanation_strengths_and_gaps() -> None:
    offer = _card("job-1")
    explainer = FakeFitExplainer()
    store = FakeOfferScoreStore()
    memory = FakeOfferMemory()

    result = _run(
        offers=(offer,),
        fit_explainer=explainer,
        score_store=store,
        offer_memory=memory,
    )

    assert len(result) == 1
    fit = result[0]
    expected_score = score_offer(
        offer, criteria=_criteria(), profile_text=_PROFILE_GOOD
    ).total
    assert fit.score == expected_score
    assert 0 <= fit.score <= 100
    assert fit.explanation
    assert fit.strengths == ("Python", "remoto")
    assert fit.unmet_requirements == ("kubernetes",)
    assert fit.status == OfferScoreStatus.SEEN
    assert store.put_calls == ["job-1"]
    assert memory.remember_calls == ["job-1"]


def test_explainer_cannot_change_score() -> None:
    offer = _card("stable")
    criteria = _criteria()
    store_without = FakeOfferScoreStore()
    store_with = FakeOfferScoreStore()
    memory_without = FakeOfferMemory()
    memory_with = FakeOfferMemory()
    explainer = FakeFitExplainer()

    without = _run(
        offers=(offer,),
        fit_explainer=None,
        score_store=store_without,
        offer_memory=memory_without,
        criteria=criteria,
    )
    with_explainer = _run(
        offers=(offer,),
        fit_explainer=explainer,
        score_store=store_with,
        offer_memory=memory_with,
        criteria=criteria,
    )

    assert without[0].score == with_explainer[0].score
    assert with_explainer[0].explanation
    assert without[0].explanation == ""


def test_persisted_ids_skipped_on_second_run() -> None:
    offer = _card("repeat")
    explainer = FakeFitExplainer()
    store = FakeOfferScoreStore()
    memory = FakeOfferMemory()

    first = _run(
        offers=(offer,),
        fit_explainer=explainer,
        score_store=store,
        offer_memory=memory,
    )
    assert len(first) == 1

    second = _run(
        offers=(offer,),
        fit_explainer=explainer,
        score_store=store,
        offer_memory=memory,
    )

    assert second == ()
    assert explainer.calls == [("repeat", first[0].score)]
    assert "repeat" in store.seen_ids()
    assert "repeat" in memory.known_ids()


def test_scoring_continues_without_explainer() -> None:
    offer = _card("no-groq")
    store = FakeOfferScoreStore()
    memory = FakeOfferMemory()

    result = _run(
        offers=(offer,),
        fit_explainer=None,
        score_store=store,
        offer_memory=memory,
    )

    assert len(result) == 1
    fit = result[0]
    assert (
        fit.score
        == score_offer(offer, criteria=_criteria(), profile_text=_PROFILE_GOOD).total
    )
    assert fit.explanation == ""
    assert fit.strengths == ()
    assert fit.unmet_requirements == ()
    assert store.put_calls == ["no-groq"]


def test_explainer_error_still_persists_score() -> None:
    offer = _card("fail-explain")
    explainer = FakeFitExplainer(error_on_id="fail-explain")
    store = FakeOfferScoreStore()
    memory = FakeOfferMemory()

    result = _run(
        offers=(offer,),
        fit_explainer=explainer,
        score_store=store,
        offer_memory=memory,
    )

    assert len(result) == 1
    fit = result[0]
    assert (
        fit.score
        == score_offer(offer, criteria=_criteria(), profile_text=_PROFILE_GOOD).total
    )
    assert fit.explanation == ""
    assert fit.strengths == ()
    assert fit.unmet_requirements == ()
    assert store.put_calls == ["fail-explain"]
    assert memory.remember_calls == ["fail-explain"]


def test_memory_failure_does_not_abort_scoring() -> None:
    offer = _card("mem-fail")
    store = FakeOfferScoreStore()
    memory = FakeOfferMemory(fail_on_remember=True)

    result = _run(
        offers=(offer,),
        fit_explainer=None,
        score_store=store,
        offer_memory=memory,
    )

    assert len(result) == 1
    assert store.put_calls == ["mem-fail"]
    assert memory.remember_calls == []


def test_empty_offers_does_not_call_explainer() -> None:
    explainer = FakeFitExplainer()
    store = FakeOfferScoreStore()
    memory = FakeOfferMemory()

    result = _run(
        offers=(),
        fit_explainer=explainer,
        score_store=store,
        offer_memory=memory,
    )

    assert result == ()
    assert explainer.calls == []


def test_put_failure_raises_offer_score_store_error() -> None:
    offers = (
        _card("first", description="Stack Python."),
        _card("second", description="Stack Python."),
    )
    store = FakeOfferScoreStore(fail_put_on="second")
    memory = FakeOfferMemory()

    with pytest.raises(OfferScoreStoreError):
        _run(
            offers=offers,
            fit_explainer=None,
            score_store=store,
            offer_memory=memory,
        )

    assert store.put_calls == []
    assert store.seen_ids() == frozenset()


def test_put_failure_retry_scores_all_offers() -> None:
    offers = (
        _card("first", description="Stack Python."),
        _card("second", description="Stack Python."),
    )
    store = FakeOfferScoreStore(fail_put_on="second")
    memory = FakeOfferMemory()

    with pytest.raises(OfferScoreStoreError):
        _run(
            offers=offers,
            fit_explainer=None,
            score_store=store,
            offer_memory=memory,
        )

    store._fail_put_on = None
    result = _run(
        offers=offers,
        fit_explainer=None,
        score_store=store,
        offer_memory=memory,
    )
    assert len(result) == 2
    assert store.seen_ids() == frozenset({"first", "second"})


def test_seen_ids_failure_raises_offer_score_store_error() -> None:
    store = FakeOfferScoreStore(fail_seen_ids=True)
    memory = FakeOfferMemory()

    with pytest.raises(OfferScoreStoreError):
        _run(
            offers=(_card("x"),),
            score_store=store,
            offer_memory=memory,
        )


def test_duplicate_id_in_same_run_is_scored_once() -> None:
    offer_a = _card("dup", description="Stack Python.")
    offer_b = _card("dup", description="Otra descripción no usada.")
    explainer = FakeFitExplainer()
    store = FakeOfferScoreStore()
    memory = FakeOfferMemory()

    result = _run(
        offers=(offer_a, offer_b),
        fit_explainer=explainer,
        score_store=store,
        offer_memory=memory,
    )

    assert len(result) == 1
    assert store.put_calls == ["dup"]
    assert explainer.calls == [("dup", result[0].score)]
    assert memory.remember_calls == ["dup"]


def test_memory_known_ids_do_not_skip_scoring() -> None:
    """Solo SQLite decide qué ofertas ya se procesaron."""
    offer = _card("mem-only-known")
    store = FakeOfferScoreStore()
    memory = FakeOfferMemory(known=frozenset({"mem-only-known"}))
    explainer = FakeFitExplainer()

    result = _run(
        offers=(offer,),
        fit_explainer=explainer,
        score_store=store,
        offer_memory=memory,
    )

    assert len(result) == 1
    assert store.put_calls == ["mem-only-known"]
    assert explainer.calls == [("mem-only-known", result[0].score)]


def test_explanation_with_secret_is_not_persisted() -> None:
    offer = _card("secret-leak")
    explainer = FakeFitExplainer(
        explanation="Clave filtrada gsk_abcdefghijklmnopqrstuvwxyz",
        strengths=("ok",),
        unmet=(),
    )
    store = FakeOfferScoreStore()
    memory = FakeOfferMemory()

    result = _run(
        offers=(offer,),
        fit_explainer=explainer,
        score_store=store,
        offer_memory=memory,
    )

    assert len(result) == 1
    assert result[0].explanation == ""
    assert result[0].strengths == ("ok",)
    assert result[0].explanation_status is ExplanationStatus.PARTIALLY_REJECTED
    record = store.get("secret-leak")
    assert record is not None
    assert record.explanation == ""
    assert record.explanation_status is ExplanationStatus.PARTIALLY_REJECTED


def test_dimension_scores_attached_to_fit() -> None:
    offer = _card("dims")
    store = FakeOfferScoreStore()
    memory = FakeOfferMemory()

    result = _run(
        offers=(offer,),
        fit_explainer=None,
        score_store=store,
        offer_memory=memory,
    )

    breakdown = score_offer(offer, criteria=_criteria(), profile_text=_PROFILE_GOOD)
    assert result[0].dimension_scores == breakdown.dimensions
    record = store.get("dims")
    assert record is not None
    assert record.dimension_scores == breakdown.dimensions


def test_already_persisted_id_skips_explainer() -> None:
    offer = _card("known")
    criteria = _criteria()
    store = FakeOfferScoreStore()
    from job_helper.domain.criteria_fingerprint import scoring_criteria_fingerprint

    prior = build_offer_fit(
        offer=offer,
        score=60,
        dimension_scores=uniform_dimension_scores(),
        explanation="pasada anterior",
        strengths=(),
        unmet_requirements=(),
        fit_threshold=70,
        scoring_fingerprint=scoring_criteria_fingerprint(
            criteria,
            profile_text=_PROFILE_GOOD,
        ),
    )
    store.put(prior)
    explainer = FakeFitExplainer()
    memory = FakeOfferMemory()

    result = _run(
        offers=(offer,),
        fit_explainer=explainer,
        score_store=store,
        offer_memory=memory,
        criteria=criteria,
        profile_text=_PROFILE_GOOD,
    )

    assert result == ()
    assert explainer.calls == []


def test_score_offers_filters_and_sorts_by_threshold() -> None:
    """Escenario 2 vía aplicación: umbral y orden descendente."""
    offers = (
        _card(
            "low",
            location="Barcelona",
            modality=WorkModality.ONSITE,
            seniority="director",
            description="Otro stack.",
        ),
        _card(
            "high",
            description="Stack Python mid remoto.",
            salary_annual_eur=50_000,
        ),
        _card(
            "mid",
            description="Stack Python.",
            seniority="mid",
            salary_annual_eur=36_000,
        ),
    )
    explainer = FakeFitExplainer()
    store = FakeOfferScoreStore()
    memory = FakeOfferMemory()
    criteria = _criteria()

    scores = {
        offer.linkedin_id: score_offer(
            offer, criteria=criteria, profile_text=_PROFILE_GOOD
        ).total
        for offer in offers
    }
    assert scores["low"] < criteria.limits.fit_threshold
    assert scores["high"] >= criteria.limits.fit_threshold
    assert scores["mid"] >= criteria.limits.fit_threshold
    assert scores["high"] > scores["mid"]

    result = _run(
        offers=offers,
        fit_explainer=explainer,
        score_store=store,
        offer_memory=memory,
        criteria=criteria,
    )

    assert [fit.offer.linkedin_id for fit in result] == ["high", "mid"]
    assert all(fit.score >= criteria.limits.fit_threshold for fit in result)
