"""Caso de uso run_daily_offer_selection con dobles in-memory."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from job_helper.application.daily_offer_selection import (
    RUN_RESULT_COMPLETED,
    RUN_RESULT_COMPLETED_EMPTY,
    RUN_RESULT_COMPLETED_PARTIAL,
    RUN_RESULT_FAILED,
    format_daily_selection,
    format_daily_selection_report,
    resolve_run_result,
    run_daily_offer_selection,
)
from job_helper.application.offer_scoring import OfferScoreStoreError
from job_helper.application.run_brake import (
    RunBlockedError,
    RunPersistenceError,
    build_run_brake,
)
from job_helper.application.run_log_writer import RunLogEntry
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
    OfferFit,
    build_offer_fit,
)
from job_helper.domain.offer_scoring import score_offer
from job_helper.infrastructure.ai.null_offer_memory import NullOfferMemory


def _criteria(*, fit_threshold: int = 70, max_offers_opened: int = 30) -> Criteria:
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
            max_offers_opened=max_offers_opened,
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


_PROFILE = """## Stack

### En aprendizaje

Python

## Experiencia

**Backend (mid):** varios años en APIs remotas.
"""


def _card(
    linkedin_id: str,
    *,
    description: str = "Stack Python mid remoto.",
    seniority: str = "mid",
    salary_annual_eur: int | None = 50_000,
) -> JobOffer:
    return JobOffer(
        linkedin_id=linkedin_id,
        title="Backend Developer",
        company="Acme",
        location="Madrid",
        modality=WorkModality.REMOTE,
        description=description,
        salary_annual_eur=salary_annual_eur,
        seniority=seniority,
        contract_type="indefinido",
        sector="software",
        url=f"https://example.test/job/{linkedin_id}",
    )


class FakeOfferSource:
    def __init__(self, cards: tuple[JobOffer, ...]) -> None:
        self._cards = cards

    def list_cards(self, search: SearchCriteria) -> tuple[JobOffer, ...]:
        del search
        return self._cards

    def open_card(self, card: JobOffer, *, criteria: Criteria) -> JobOffer:
        del criteria
        return card.model_copy(update={"description": card.description or "detalle"})


class FakeOfferScoreStore:
    def __init__(self, *, fail_put_on: str | None = None) -> None:
        self._records: dict[str, OfferFit] = {}
        self._exclusions: dict[str, str] = {}
        self._fail_put_on = fail_put_on
        self.put_calls: list[str] = []
        self.exclusion_calls: list[str] = []

    def get(self, linkedin_id: str):
        return self._records.get(linkedin_id)

    def seen_ids(self) -> frozenset[str]:
        return frozenset(self._records)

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

    def scored_ids_for_fingerprint(self, scoring_fingerprint: str) -> frozenset[str]:
        return frozenset(
            linkedin_id
            for linkedin_id, fit in self._records.items()
            if fit.scoring_fingerprint == scoring_fingerprint
        )

    def record_exclusion(
        self,
        linkedin_id: str,
        *,
        criteria_fingerprint: str,
    ) -> None:
        if linkedin_id in self._records:
            return
        self._exclusions[linkedin_id] = criteria_fingerprint
        self.exclusion_calls.append(linkedin_id)

    def put(self, fit: OfferFit) -> None:
        offer_id = fit.offer.linkedin_id
        self.put_calls.append(offer_id)
        if self._fail_put_on == offer_id:
            raise OSError("write failed")
        self._records[offer_id] = fit

    def put_all(
        self,
        fits: tuple[OfferFit, ...],
        *,
        recovery=None,
    ) -> None:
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


class FailingReadStore:
    def collection_skip_plan(
        self,
        *,
        criteria_fingerprint: str,
        scoring_fingerprint: str = "",
    ):
        del criteria_fingerprint, scoring_fingerprint
        raise OSError("disk")

    def seen_ids(self) -> frozenset[str]:
        raise OSError("disk")

    def scored_ids_for_fingerprint(self, scoring_fingerprint: str) -> frozenset[str]:
        del scoring_fingerprint
        raise OSError("disk")

    def record_exclusion(
        self,
        linkedin_id: str,
        *,
        criteria_fingerprint: str,
    ) -> None:
        del linkedin_id, criteria_fingerprint

    def put(self, fit: OfferFit) -> None:
        del fit

    def put_all(self, fits: tuple[OfferFit, ...], *, recovery=None) -> None:
        del recovery
        for fit in fits:
            self.put(fit)

    def load_recovery_snapshot(self):
        return None


class FakeRunBlocker:
    def __init__(self, *, blocked: bool = False) -> None:
        self._blocked = blocked

    def blocked(self) -> bool:
        return self._blocked

    def block(self, *, signal: str, when: datetime) -> None:
        del signal, when
        self._blocked = True


class FakeRunLog:
    def __init__(self, *, fail_write: bool = False) -> None:
        self.entries: list[RunLogEntry] = []
        self._fail_write = fail_write

    def write(self, entry: RunLogEntry) -> None:
        if self._fail_write:
            raise OSError("log full")
        self.entries.append(entry)


def _run(
    *,
    cards: tuple[JobOffer, ...],
    criteria: Criteria | None = None,
    score_store: FakeOfferScoreStore | None = None,
    blocked: bool = False,
    log: FakeRunLog | None = None,
) -> tuple:
    criteria = criteria or _criteria()
    store = score_store or FakeOfferScoreStore()
    clock = lambda: datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)  # noqa: E731
    run_log = log or FakeRunLog()
    brake = build_run_brake(FakeRunBlocker(blocked=blocked), run_log, clock=clock)
    result = run_daily_offer_selection(
        criteria=criteria,
        profile_text=_PROFILE,
        source=FakeOfferSource(cards),
        score_store=store,
        offer_memory=NullOfferMemory(),
        brake=brake,
        fit_explainer=None,
        startup_sleep=lambda _seconds: None,
        between_steps=lambda: 0.0,
        step_sleep=lambda _seconds: None,
    )
    return result, store, run_log


def test_resolve_run_result_distinguishes_outcomes() -> None:
    fit = build_offer_fit(
        offer=_card("x"),
        score=80,
        dimension_scores=score_offer(
            _card("x"), criteria=_criteria(), profile_text=_PROFILE
        ).dimensions,
        explanation="",
        strengths=(),
        unmet_requirements=(),
        fit_threshold=70,
    )
    assert (
        resolve_run_result(selection=(fit,), quota_partial=False)
        == RUN_RESULT_COMPLETED
    )
    assert (
        resolve_run_result(selection=(), quota_partial=False)
        == RUN_RESULT_COMPLETED_EMPTY
    )
    assert (
        resolve_run_result(selection=(fit,), quota_partial=True)
        == RUN_RESULT_COMPLETED_PARTIAL
    )


def test_daily_selection_returns_exactly_five_best() -> None:
    criteria = _criteria(fit_threshold=0)
    salaries = (62_000, 58_000, 54_000, 50_000, 46_000, 42_000, 38_000)
    cards = tuple(
        _card(str(index), salary_annual_eur=salary)
        for index, salary in enumerate(salaries)
    )
    ranked = sorted(
        cards,
        key=lambda offer: (
            -score_offer(offer, criteria=criteria, profile_text=_PROFILE).total,
            offer.linkedin_id,
        ),
    )
    expected_ids = [offer.linkedin_id for offer in ranked[:5]]

    result, _, _ = _run(cards=cards, criteria=criteria)

    assert len(result.offers) == 5
    assert [fit.offer.linkedin_id for fit in result.offers] == expected_ids
    scores = [fit.score for fit in result.offers]
    assert scores == sorted(scores, reverse=True)


def test_daily_selection_respects_threshold_and_order() -> None:
    low = _card("low", seniority="director", description="Otro stack.")
    high = _card(
        "high",
        description="Stack Python mid remoto.",
        salary_annual_eur=55_000,
    )
    mid = _card("mid", description="Stack Python.", salary_annual_eur=40_000)
    criteria = _criteria()
    result, _, _ = _run(cards=(low, high, mid), criteria=criteria)

    assert len(result.offers) == 2
    assert [fit.offer.linkedin_id for fit in result.offers] == ["high", "mid"]
    assert all(fit.score >= criteria.limits.fit_threshold for fit in result.offers)
    assert result.offers[0].score >= result.offers[1].score


def test_daily_selection_empty_message_when_none_match() -> None:
    card = _card("low", seniority="director", description="Sin Python.")
    criteria = _criteria(fit_threshold=100)
    result, _, _ = _run(cards=(card,), criteria=criteria)
    assert result.offers == ()
    assert "100" in result.empty_message
    assert "Se evaluaron" in format_daily_selection_report(result)


def test_repeat_run_skips_processed_ids() -> None:
    card = _card("once")
    store = FakeOfferScoreStore()
    result1, store, log1 = _run(cards=(card,), score_store=store)
    assert len(result1.offers) == 1
    assert log1.entries[-1].result == RUN_RESULT_COMPLETED
    result2, store, log2 = _run(cards=(card,), score_store=store)
    assert result2.offers == ()
    assert log2.entries[-1].result == RUN_RESULT_COMPLETED_EMPTY
    assert "once" in store.seen_ids()


def test_run_blocked_before_start() -> None:
    log = FakeRunLog()
    with pytest.raises(RunBlockedError):
        _run(cards=(_card("x"),), blocked=True, log=log)
    assert log.entries == []


def test_quota_exhaustion_logs_completed_partial() -> None:
    cards = (_card("one"), _card("two"))
    criteria = _criteria(max_offers_opened=1, fit_threshold=0)
    result, _, log = _run(cards=cards, criteria=criteria)
    assert len(result.offers) == 1
    assert log.entries[-1].result == RUN_RESULT_COMPLETED_PARTIAL


def test_score_store_read_failure_logs_failed() -> None:
    clock = lambda: datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)  # noqa: E731
    log = FakeRunLog()
    brake = build_run_brake(FakeRunBlocker(), log, clock=clock)
    with pytest.raises(OfferScoreStoreError):
        run_daily_offer_selection(
            criteria=_criteria(),
            profile_text=_PROFILE,
            source=FakeOfferSource((_card("fail"),)),
            score_store=FailingReadStore(),
            offer_memory=NullOfferMemory(),
            brake=brake,
            fit_explainer=None,
            startup_sleep=lambda _seconds: None,
            between_steps=lambda: 0.0,
            step_sleep=lambda _seconds: None,
        )
    assert log.entries[-1].result == RUN_RESULT_FAILED


def test_score_store_put_failure_records_failed_in_run_log() -> None:
    cards = (_card("first"), _card("second"))
    store = FakeOfferScoreStore(fail_put_on="second")
    log = FakeRunLog()
    with pytest.raises(OfferScoreStoreError):
        _run(cards=cards, score_store=store, log=log)
    assert log.entries[-1].result == RUN_RESULT_FAILED


def test_run_log_persistence_error_is_not_swallowed() -> None:
    clock = lambda: datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)  # noqa: E731
    log = FakeRunLog(fail_write=True)
    brake = build_run_brake(FakeRunBlocker(), log, clock=clock)
    with pytest.raises(RunPersistenceError):
        run_daily_offer_selection(
            criteria=_criteria(),
            profile_text=_PROFILE,
            source=FakeOfferSource((_card("ok"),)),
            score_store=FakeOfferScoreStore(),
            offer_memory=NullOfferMemory(),
            brake=brake,
            fit_explainer=None,
            startup_sleep=lambda _seconds: None,
            between_steps=lambda: 0.0,
            step_sleep=lambda _seconds: None,
        )


def test_works_without_groq_or_mem0() -> None:
    result, _, log = _run(cards=(_card("plain"),))
    assert len(result.offers) == 1
    assert log.entries[-1].result == RUN_RESULT_COMPLETED
    report = format_daily_selection_report(result)
    assert "(sin evaluar)" in report
    assert "  (ninguno)" not in report


class MultiSearchOfferSource:
    def __init__(self, cards_by_search: list[tuple[JobOffer, ...]]) -> None:
        self._cards_by_search = cards_by_search
        self._index = 0

    def list_cards(self, search: SearchCriteria) -> tuple[JobOffer, ...]:
        del search
        if self._index >= len(self._cards_by_search):
            return ()
        cards = self._cards_by_search[self._index]
        self._index += 1
        return cards

    def open_card(self, card: JobOffer, *, criteria: Criteria) -> JobOffer:
        del criteria
        return card


def test_empty_search_then_quota_yields_completed_not_failed() -> None:
    criteria = Criteria(
        searches=(
            SearchCriteria(
                roles=("backend",),
                locations=("Madrid",),
                modalities=(WorkModality.REMOTE,),
                posted_within="f_TPR=r86400",
            ),
            SearchCriteria(
                roles=("data",),
                locations=("Barcelona",),
                modalities=(WorkModality.REMOTE,),
                posted_within="f_TPR=r86400",
            ),
        ),
        limits=ExecutionLimits(
            max_searches=1,
            max_offers_opened=30,
            max_profiles_visited=3,
            fit_threshold=70,
        ),
        company_trust_signals=("verified_page",),
        accepted_languages=("español", "inglés"),
        preferences=_criteria().preferences,
        exclusions=_criteria().exclusions,
        rubric=_criteria().rubric,
        rules=_criteria().rules,
    )
    clock = lambda: datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)  # noqa: E731
    log = FakeRunLog()
    brake = build_run_brake(FakeRunBlocker(), log, clock=clock)
    result = run_daily_offer_selection(
        criteria=criteria,
        profile_text=_PROFILE,
        source=MultiSearchOfferSource([(), ()]),
        score_store=FakeOfferScoreStore(),
        offer_memory=NullOfferMemory(),
        brake=brake,
        fit_explainer=None,
        startup_sleep=lambda _seconds: None,
        between_steps=lambda: 0.0,
        step_sleep=lambda _seconds: None,
    )
    assert result.offers == ()
    assert log.entries[-1].result == RUN_RESULT_COMPLETED_PARTIAL


def test_finalize_run_deferred_leaves_logging_to_caller() -> None:
    clock = lambda: datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)  # noqa: E731
    log = FakeRunLog()
    brake = build_run_brake(FakeRunBlocker(), log, clock=clock)
    from job_helper.application.daily_offer_selection import DailySelectionRun

    outcome = run_daily_offer_selection(
        criteria=_criteria(),
        profile_text=_PROFILE,
        source=FakeOfferSource((_card("plain"),)),
        score_store=FakeOfferScoreStore(),
        offer_memory=NullOfferMemory(),
        brake=brake,
        fit_explainer=None,
        startup_sleep=lambda _seconds: None,
        between_steps=lambda: 0.0,
        step_sleep=lambda _seconds: None,
        finalize_run=False,
    )
    assert isinstance(outcome, DailySelectionRun)
    assert log.entries == []


def test_format_shows_none_when_explanation_was_evaluated_empty() -> None:
    card = _card("fmt")
    criteria = _criteria()
    breakdown = score_offer(card, criteria=criteria, profile_text=_PROFILE)
    fit = build_offer_fit(
        offer=card,
        score=breakdown.total,
        dimension_scores=breakdown.dimensions,
        explanation="Evaluado sin detalle.",
        strengths=(),
        unmet_requirements=(),
        fit_threshold=criteria.limits.fit_threshold,
        explanation_status=ExplanationStatus.EVALUATED,
        explanation_fields=ExplanationFieldStatuses.uniform(
            ExplanationStatus.EVALUATED
        ),
    )
    text = format_daily_selection(fit)
    assert "  (ninguno)" in text
    assert "(sin evaluar)" not in text


def test_format_includes_required_fields() -> None:
    card = _card("fmt")
    criteria = _criteria()
    breakdown = score_offer(card, criteria=criteria, profile_text=_PROFILE)
    fit = build_offer_fit(
        offer=card,
        score=breakdown.total,
        dimension_scores=breakdown.dimensions,
        explanation="Buen encaje.",
        strengths=("Python",),
        unmet_requirements=("k8s",),
        fit_threshold=criteria.limits.fit_threshold,
        explanation_status=ExplanationStatus.EVALUATED,
        explanation_fields=ExplanationFieldStatuses.uniform(
            ExplanationStatus.EVALUATED
        ),
    )
    text = format_daily_selection(fit)
    assert card.title in text
    assert card.company in text
    assert card.url in text
    assert "stack_fit=" in text
    assert "Python" in text
    assert "k8s" in text
