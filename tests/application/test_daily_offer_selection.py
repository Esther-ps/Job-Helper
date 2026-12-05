"""Caso de uso run_daily_offer_selection con dobles in-memory."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from job_helper.application.daily_offer_selection import (
    format_daily_selection,
    format_daily_selection_report,
    run_daily_offer_selection,
)
from job_helper.application.offer_scoring import OfferScoreStoreError
from job_helper.application.run_brake import RunBlockedError, build_run_brake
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
from job_helper.domain.offer_fit import OfferFit, build_offer_fit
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

### Dominado

Python

## Experiencia

mid remoto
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
    def __init__(self) -> None:
        self._records: dict[str, OfferFit] = {}

    def seen_ids(self) -> frozenset[str]:
        return frozenset(self._records)

    def put(self, fit: OfferFit) -> None:
        self._records[fit.offer.linkedin_id] = fit


class FailingReadStore:
    def seen_ids(self) -> frozenset[str]:
        raise OSError("disk")

    def put(self, fit: OfferFit) -> None:
        del fit


class FakeRunBlocker:
    def __init__(self, *, blocked: bool = False) -> None:
        self._blocked = blocked

    def blocked(self) -> bool:
        return self._blocked

    def block(self, *, signal: str, when: datetime) -> None:
        del signal, when
        self._blocked = True


class FakeRunLog:
    def __init__(self) -> None:
        self.entries: list[RunLogEntry] = []

    def write(self, entry: RunLogEntry) -> None:
        self.entries.append(entry)


def _run(
    *,
    cards: tuple[JobOffer, ...],
    criteria: Criteria | None = None,
    score_store: FakeOfferScoreStore | None = None,
    blocked: bool = False,
) -> tuple:
    criteria = criteria or _criteria()
    store = score_store or FakeOfferScoreStore()
    clock = lambda: datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)  # noqa: E731
    log = FakeRunLog()
    brake = build_run_brake(FakeRunBlocker(blocked=blocked), log, clock=clock)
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
    return result, store, log


def test_daily_selection_never_returns_more_than_five() -> None:
    cards = tuple(_card(str(index)) for index in range(6))
    result, _, _ = _run(cards=cards)
    assert len(result.offers) <= 5


def test_daily_selection_respects_threshold_and_order() -> None:
    low = _card("low", seniority="director", description="Otro stack.")
    high = _card(
        "high", description="Stack Python mid remoto.", salary_annual_eur=55_000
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
    assert "Ninguna oferta" in format_daily_selection_report(result)


def test_repeat_run_skips_processed_ids() -> None:
    card = _card("once")
    store = FakeOfferScoreStore()
    result1, store, _ = _run(cards=(card,), score_store=store)
    assert len(result1.offers) == 1
    result2, store, _ = _run(cards=(card,), score_store=store)
    assert result2.offers == ()
    assert "once" in store.seen_ids()


def test_run_blocked_before_start() -> None:
    with pytest.raises(RunBlockedError):
        _run(cards=(_card("x"),), blocked=True)


def test_run_log_written_on_success() -> None:
    result, _, log = _run(cards=(_card("logged"),))
    assert len(result.offers) == 1
    assert len(log.entries) == 1
    assert log.entries[0].result == "completed"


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
    )
    text = format_daily_selection(fit)
    assert card.title in text
    assert card.company in text
    assert card.url in text
    assert "stack_fit=" in text
    assert "Python" in text
    assert "k8s" in text


def test_score_store_failure_finishes_with_failed_and_reraises() -> None:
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
    assert log.entries[-1].result == "failed"
