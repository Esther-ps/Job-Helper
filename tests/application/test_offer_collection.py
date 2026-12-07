"""Orquestador collect_offers con OfferSource fake."""

from __future__ import annotations

import pytest

from job_helper.application.browser_session import BrowserSessionError
from job_helper.application.collection_skip import CollectionSkipPlan
from job_helper.application.offer_collection import (
    OfferCollectionQuotaExceeded,
    collect_offers,
)
from job_helper.application.run_brake import RiskDetectedError, RunBlockedError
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
from job_helper.domain.risk_signal import RiskSignal
from job_helper.domain.volume_budget import VolumeBudget
from job_helper.shared.errors import DomainError


def _criteria(*searches: SearchCriteria) -> Criteria:
    return Criteria(
        searches=searches
        or (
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
        company_trust_signals=("verified_page",),
        accepted_languages=("español", "inglés"),
        preferences=Preferences(
            locations=("Madrid",),
            salary=SalaryPreference(minimum=36_000, desired=50_000),
            primary_modality=WorkModality.REMOTE,
            company_size=(CompanySizeRange(minimum=11, maximum=50),),
        ),
        exclusions=Exclusions(
            title_words=("prácticas",),
            description_words=("sin remunerar",),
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


def _card(
    linkedin_id: str,
    *,
    title: str = "Backend Developer",
    description: str = "",
) -> JobOffer:
    return JobOffer(
        linkedin_id=linkedin_id,
        title=title,
        company="Acme",
        location="Madrid",
        modality=WorkModality.REMOTE,
        description=description,
        salary_annual_eur=None,
        seniority="mid",
        contract_type="indefinido",
        sector="software",
        url=f"https://example.test/job/{linkedin_id}",
    )


def _budget() -> VolumeBudget:
    criteria = _criteria()
    return VolumeBudget(limits=criteria.limits)


class FakeOfferSource:
    def __init__(
        self,
        cards_by_search: list[tuple[JobOffer, ...]] | None = None,
        *,
        enrich: dict[str, JobOffer] | None = None,
        list_error: Exception | None = None,
        open_error: Exception | None = None,
        open_errors: dict[str, Exception] | None = None,
    ) -> None:
        self._cards_by_search = list(cards_by_search or ())
        self._search_index = 0
        self._enrich = enrich or {}
        self._list_error = list_error
        self._open_error = open_error
        self._open_errors = open_errors or {}
        self.open_calls: list[JobOffer] = []
        self.list_calls: list[SearchCriteria] = []

    def list_cards(self, search: SearchCriteria) -> tuple[JobOffer, ...]:
        if self._list_error is not None:
            raise self._list_error
        self.list_calls.append(search)
        if self._search_index >= len(self._cards_by_search):
            return ()
        cards = self._cards_by_search[self._search_index]
        self._search_index += 1
        return cards

    def open_card(self, card: JobOffer, *, criteria: Criteria) -> JobOffer:
        self.open_calls.append(card)
        if card.linkedin_id in self._open_errors:
            raise self._open_errors[card.linkedin_id]
        if self._open_error is not None:
            raise self._open_error
        if card.linkedin_id in self._enrich:
            return self._enrich[card.linkedin_id]
        return card.model_copy(update={"description": card.description or "Detalle"})


class RecordingBudget:
    """Espía de ``VolumeBudget``: registra cuándo se consume cada cupo."""

    def __init__(self, budget: VolumeBudget) -> None:
        self._budget = budget
        self.search_consumptions = 0
        self.offer_consumptions = 0

    def ensure_search_available(self) -> None:
        self._budget.ensure_search_available()

    def ensure_offer_available(self) -> None:
        self._budget.ensure_offer_available()

    def consume_search(self) -> RecordingBudget:
        self.search_consumptions += 1
        self._budget = self._budget.consume_search()
        return self

    def consume_offer_opened(self) -> RecordingBudget:
        self.offer_consumptions += 1
        self._budget = self._budget.consume_offer_opened()
        return self


def _skip_plan(
    *,
    scored: frozenset[str] | None = None,
    excluded: frozenset[str] | None = None,
) -> CollectionSkipPlan:
    return CollectionSkipPlan(
        scored=scored or frozenset(),
        excluded=excluded or frozenset(),
    )


def _run_collect(
    *,
    criteria: Criteria | None = None,
    budget: VolumeBudget | None = None,
    skip_plan: CollectionSkipPlan | None = None,
    source: FakeOfferSource,
    sleep_calls: list[float] | None = None,
) -> tuple[tuple[JobOffer, ...], VolumeBudget]:
    captured: list[float] = []

    def fake_sleep(seconds: float) -> None:
        if sleep_calls is not None:
            sleep_calls.append(seconds)
        captured.append(seconds)

    outcome = collect_offers(
        criteria=criteria or _criteria(),
        budget=budget or _budget(),
        skip_plan=skip_plan or _skip_plan(),
        source=source,
        brake=object(),  # type: ignore[arg-type]
        between_steps=lambda: 0.0,
        sleep=fake_sleep,
    )
    return outcome.offers, outcome.budget


def test_skips_seen_linkedin_ids() -> None:
    source = FakeOfferSource([(_card("seen-1"), _card("new-1"))])
    offers, budget = _run_collect(
        skip_plan=_skip_plan(scored=frozenset({"seen-1"})),
        source=source,
    )
    assert [o.linkedin_id for o in offers] == ["new-1"]
    assert len(source.open_calls) == 1
    assert source.open_calls[0].linkedin_id == "new-1"
    assert budget.offers_opened == 1


def test_card_exclusion_skips_open() -> None:
    source = FakeOfferSource([(_card("1", title="Oferta de prácticas"),)])
    offers, budget = _run_collect(source=source)
    assert offers == ()
    assert source.open_calls == []
    assert budget.offers_opened == 0


def test_detail_exclusion_drops_offer() -> None:
    card = _card("1")
    enriched = _card("1", description="Trabajo sin remunerar en remoto")
    source = FakeOfferSource([(card,)], enrich={"1": enriched})
    offers, budget = _run_collect(source=source)
    assert offers == ()
    assert len(source.open_calls) == 1
    assert budget.offers_opened == 1


def test_unknown_modality_card_kept_when_detail_confirms_remote() -> None:
    criteria = _criteria()
    card = _card("1").model_copy(
        update={"modality": WorkModality.UNKNOWN, "location": "Valencia"},
    )
    enriched = card.model_copy(
        update={
            "modality": WorkModality.REMOTE,
            "description": "100% remoto",
            "location": "Valencia",
        },
    )
    source = FakeOfferSource([(card,)], enrich={"1": enriched})
    offers, budget = _run_collect(source=source, criteria=criteria)
    assert [o.linkedin_id for o in offers] == ["1"]
    assert offers[0].modality is WorkModality.REMOTE
    assert budget.offers_opened == 1


def test_deduplicate_same_id() -> None:
    source = FakeOfferSource([(_card("dup"), _card("dup"), _card("other"))])
    offers, budget = _run_collect(source=source)
    assert [o.linkedin_id for o in offers] == ["dup", "other"]
    assert len(source.open_calls) == 2
    assert budget.offers_opened == 2


def test_search_quota_only_on_success() -> None:
    class FlakySource(FakeOfferSource):
        def list_cards(self, search: SearchCriteria) -> tuple[JobOffer, ...]:
            self.list_calls.append(search)
            if len(self.list_calls) == 1:
                return (_card("1"),)
            raise BrowserSessionError(message="fallo de red")

    flaky = FlakySource()
    criteria = _criteria(
        SearchCriteria(
            roles=("a",),
            locations=("Madrid",),
            modalities=(WorkModality.REMOTE,),
            posted_within="f_TPR=r86400",
        ),
        SearchCriteria(
            roles=("b",),
            locations=("Barcelona",),
            modalities=(WorkModality.REMOTE,),
            posted_within="f_TPR=r86400",
        ),
    )
    budget = RecordingBudget(VolumeBudget(limits=criteria.limits))
    with pytest.raises(BrowserSessionError):
        collect_offers(
            criteria=criteria,
            budget=budget,  # type: ignore[arg-type]
            skip_plan=_skip_plan(),
            source=flaky,
            brake=object(),  # type: ignore[arg-type]
            between_steps=lambda: 0.0,
            sleep=lambda _: None,
        )
    assert len(flaky.list_calls) == 2
    assert len(flaky.open_calls) == 1
    assert budget.search_consumptions == 1
    assert budget.offer_consumptions == 1


def test_search_quota_not_consumed_when_list_fails_first() -> None:
    source = FakeOfferSource(list_error=BrowserSessionError(message="fallo de red"))
    budget = RecordingBudget(_budget())
    with pytest.raises(BrowserSessionError):
        collect_offers(
            criteria=_criteria(),
            budget=budget,  # type: ignore[arg-type]
            skip_plan=_skip_plan(),
            source=source,
            brake=object(),  # type: ignore[arg-type]
            between_steps=lambda: 0.0,
            sleep=lambda _: None,
        )
    assert budget.search_consumptions == 0
    assert budget.offer_consumptions == 0
    assert source.open_calls == []


def test_offer_quota_conditional() -> None:
    source = FakeOfferSource(
        [
            (
                _card("excluded", title="prácticas remuneradas"),
                _card("ok"),
            ),
        ],
    )
    offers, budget = _run_collect(source=source)
    assert [o.linkedin_id for o in offers] == ["ok"]
    assert len(source.open_calls) == 1
    assert budget.offers_opened == 1


def test_propagates_browser_error_from_list_cards() -> None:
    source = FakeOfferSource(list_error=BrowserSessionError(message="timeout"))
    with pytest.raises(BrowserSessionError):
        _run_collect(source=source)


def test_propagates_browser_error_from_open_card() -> None:
    source = FakeOfferSource(
        [(_card("1"),)],
        open_error=BrowserSessionError(message="página no disponible"),
    )
    with pytest.raises(BrowserSessionError):
        _run_collect(source=source)


def test_collection_diagnostics_count_branches() -> None:
    source = FakeOfferSource(
        [(_card("seen"), _card("bad"), _card("good"))],
        open_errors={
            "bad": BrowserSessionError(
                message="Error de extracción",
                discard_reason="extraction_failed",
            ),
        },
    )
    outcome = collect_offers(
        criteria=_criteria(),
        budget=_budget(),
        skip_plan=_skip_plan(scored=frozenset({"seen"})),
        source=source,
        brake=object(),  # type: ignore[arg-type]
        between_steps=lambda: 0.0,
        sleep=lambda _: None,
    )
    diag = outcome.diagnostics
    assert diag.cards_identified == 3
    assert diag.skipped_already_scored >= 1
    assert diag.incomplete_detail == 1
    assert len(diag.detail_discards) == 1
    assert diag.detail_discards[0].linkedin_id == "bad"
    assert diag.collected == 1
    assert [o.linkedin_id for o in outcome.offers] == ["good"]


def test_detail_failure_does_not_record_criteria_exclusion() -> None:
    exclusions: list[str] = []

    source = FakeOfferSource(
        [(_card("bad"),)],
        open_errors={
            "bad": BrowserSessionError(
                message="Error de extracción",
                discard_reason="extraction_failed",
            ),
        },
    )
    collect_offers(
        criteria=_criteria(),
        budget=_budget(),
        skip_plan=_skip_plan(),
        source=source,
        brake=object(),  # type: ignore[arg-type]
        record_exclusion=exclusions.append,
        between_steps=lambda: 0.0,
        sleep=lambda _: None,
    )
    assert exclusions == []


def test_skips_unreadable_job_detail_and_collects_next_offer() -> None:
    source = FakeOfferSource(
        [(_card("bad"), _card("good"))],
        open_errors={
            "bad": BrowserSessionError(
                message="Error de extracción",
                discard_reason="extraction_failed",
            ),
        },
    )
    offers, budget = _run_collect(source=source)
    assert [offer.linkedin_id for offer in offers] == ["good"]
    assert [card.linkedin_id for card in source.open_calls] == ["bad", "good"]
    assert budget.offers_opened == 2


@pytest.mark.parametrize(
    "error",
    [
        RunBlockedError("bloqueado"),
        RiskDetectedError(RiskSignal.CAPTCHA),
    ],
)
def test_propagates_brake_errors(error: Exception) -> None:
    source = FakeOfferSource(list_error=error)
    with pytest.raises(type(error)):
        _run_collect(source=source)


def test_propagates_volume_budget_exceeded() -> None:
    criteria = _criteria()
    budget = VolumeBudget(
        limits=ExecutionLimits(
            max_searches=0,
            max_offers_opened=30,
            max_profiles_visited=3,
            fit_threshold=70,
        ),
    )
    source = FakeOfferSource([(_card("1"),)])
    with pytest.raises(DomainError) as exc_info:
        collect_offers(
            criteria=criteria,
            budget=budget,
            skip_plan=_skip_plan(),
            source=source,
            brake=object(),  # type: ignore[arg-type]
            between_steps=lambda: 0.0,
            sleep=lambda _: None,
        )
    assert exc_info.value.code == "volume_budget.searches.exceeded"


def test_exhausted_search_quota_prevents_listing() -> None:
    criteria = _criteria()
    limits = criteria.limits.model_copy(update={"max_searches": 0})
    source = FakeOfferSource([(_card("1"),)])
    with pytest.raises(DomainError) as exc_info:
        collect_offers(
            criteria=criteria,
            budget=VolumeBudget(limits=limits),
            skip_plan=_skip_plan(),
            source=source,
            brake=object(),  # type: ignore[arg-type]
            between_steps=lambda: 0.0,
            sleep=lambda _: None,
        )
    assert exc_info.value.code == "volume_budget.searches.exceeded"
    assert source.list_calls == []
    assert source.open_calls == []


def test_exhausted_offer_quota_after_search_is_quota_not_technical_failure() -> None:
    criteria = _criteria()
    limits = criteria.limits.model_copy(update={"max_offers_opened": 0})
    source = FakeOfferSource([(_card("1"),)])
    with pytest.raises(OfferCollectionQuotaExceeded) as exc_info:
        collect_offers(
            criteria=criteria,
            budget=VolumeBudget(limits=limits),
            skip_plan=_skip_plan(),
            source=source,
            brake=object(),  # type: ignore[arg-type]
            between_steps=lambda: 0.0,
            sleep=lambda _: None,
        )
    err = exc_info.value
    assert err.code == "volume_budget.offers_opened.exceeded"
    assert err.partial_offers == ()
    assert err.partial_budget.searches_used == 1
    assert len(source.list_calls) == 1
    assert source.open_calls == []


def test_search_quota_exhausted_after_empty_search_counts_as_progress() -> None:
    criteria = _criteria(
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
    )
    limits = criteria.limits.model_copy(update={"max_searches": 1})
    source = FakeOfferSource([(), (_card("unused"),)])
    with pytest.raises(OfferCollectionQuotaExceeded) as exc_info:
        collect_offers(
            criteria=criteria,
            budget=VolumeBudget(limits=limits),
            skip_plan=_skip_plan(),
            source=source,
            brake=object(),  # type: ignore[arg-type]
            between_steps=lambda: 0.0,
            sleep=lambda _: None,
        )
    err = exc_info.value
    assert err.partial_offers == ()
    assert err.partial_budget.searches_used == 1
    assert err.code == "volume_budget.searches.exceeded"
    assert len(source.list_calls) == 1


def test_search_quota_exhausted_after_progress_preserves_offers_and_budget() -> None:
    criteria = _criteria(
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
    )
    limits = criteria.limits.model_copy(update={"max_searches": 1})
    source = FakeOfferSource([(_card("first", description=""),)])
    with pytest.raises(OfferCollectionQuotaExceeded) as exc_info:
        collect_offers(
            criteria=criteria,
            budget=VolumeBudget(limits=limits),
            skip_plan=_skip_plan(),
            source=source,
            brake=object(),  # type: ignore[arg-type]
            between_steps=lambda: 0.0,
            sleep=lambda _: None,
        )
    err = exc_info.value
    assert [o.linkedin_id for o in err.partial_offers] == ["first"]
    assert err.partial_budget.searches_used == 1
    assert err.code == "volume_budget.searches.exceeded"
    assert len(source.list_calls) == 1


def test_offer_quota_exhausted_after_progress_preserves_offers_and_budget() -> None:
    criteria = _criteria()
    limits = criteria.limits.model_copy(update={"max_offers_opened": 1})
    source = FakeOfferSource([(_card("one"), _card("two"))])
    with pytest.raises(OfferCollectionQuotaExceeded) as exc_info:
        collect_offers(
            criteria=criteria,
            budget=VolumeBudget(limits=limits),
            skip_plan=_skip_plan(),
            source=source,
            brake=object(),  # type: ignore[arg-type]
            between_steps=lambda: 0.0,
            sleep=lambda _: None,
        )
    err = exc_info.value
    assert [o.linkedin_id for o in err.partial_offers] == ["one"]
    assert err.partial_budget.offers_opened == 1
    assert err.code == "volume_budget.offers_opened.exceeded"
    assert len(source.open_calls) == 1


def test_zero_offer_limit_with_empty_search_still_raises_domain_error() -> None:
    criteria = _criteria()
    limits = criteria.limits.model_copy(
        update={"max_offers_opened": 0, "max_searches": 0}
    )
    source = FakeOfferSource([(_card("1"),)])
    with pytest.raises(DomainError) as exc_info:
        collect_offers(
            criteria=criteria,
            budget=VolumeBudget(limits=limits),
            skip_plan=_skip_plan(),
            source=source,
            brake=object(),  # type: ignore[arg-type]
            between_steps=lambda: 0.0,
            sleep=lambda _: None,
        )
    assert exc_info.value.code == "volume_budget.searches.exceeded"
    assert source.open_calls == []


def test_detail_id_mismatch_rejected_without_consuming_offer_quota() -> None:
    source = FakeOfferSource(
        [(_card("1"),)],
        enrich={"1": _card("otro", description="Detalle")},
    )
    budget = RecordingBudget(_budget())
    with pytest.raises(BrowserSessionError):
        collect_offers(
            criteria=_criteria(),
            budget=budget,  # type: ignore[arg-type]
            skip_plan=_skip_plan(),
            source=source,
            brake=object(),  # type: ignore[arg-type]
            between_steps=lambda: 0.0,
            sleep=lambda _: None,
        )
    assert budget.search_consumptions == 1
    assert budget.offer_consumptions == 0
    assert len(source.open_calls) == 1
