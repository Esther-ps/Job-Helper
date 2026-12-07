"""Persistencia SQLite de puntuaciones por oferta."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from tests.uniform_dimension_scores import uniform_dimension_scores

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
from job_helper.domain.dimension_status import (
    DimensionValueStatus,
    OfferDimensionStatuses,
    ScoringReliability,
)
from job_helper.domain.offer_fit import (
    ExplanationFieldStatuses,
    ExplanationStatus,
    OfferFit,
    OfferScoreStatus,
    build_offer_fit,
)
from job_helper.infrastructure.storage.offer_score_sqlite import SqliteOfferScoreStore

_SECRET_DESCRIPTION = (
    "Descripción larga de la oferta con stack Python y contacto hiring@secret.test"
)
_CONTACT_SNIPPET = "hiring@secret.test"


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


def _offer(linkedin_id: str) -> JobOffer:
    return JobOffer(
        linkedin_id=linkedin_id,
        title="Backend Developer",
        company="Acme",
        location="Madrid",
        modality=WorkModality.REMOTE,
        description=_SECRET_DESCRIPTION,
        salary_annual_eur=None,
        seniority="mid",
        contract_type="indefinido",
        sector="software",
        url=f"https://example.test/job/{linkedin_id}",
    )


def _fit(offer: JobOffer, *, score: int = 80) -> OfferFit:
    return build_offer_fit(
        offer=offer,
        score=score,
        dimension_scores=uniform_dimension_scores(),
        explanation="Encaje razonable sin datos de contacto.",
        strengths=("Python",),
        unmet_requirements=("kubernetes",),
        fit_threshold=70,
    )


class _Memory:
    def __init__(self) -> None:
        self._known: set[str] = set()
        self.remember_calls: list[OfferFit] = []

    def remember(self, fit: OfferFit) -> None:
        self.remember_calls.append(fit)
        self._known.add(fit.offer.linkedin_id)

    def known_ids(self) -> frozenset[str]:
        return frozenset(self._known)


def _table_columns(conn: sqlite3.Connection) -> tuple[str, ...]:
    rows = conn.execute("PRAGMA table_info(offer_scores)").fetchall()
    return tuple(row[1] for row in rows)


def test_sqlite_round_trip_put_get_and_seen_ids(tmp_path: Path) -> None:
    db = tmp_path / "offer-scores.sqlite"
    store = SqliteOfferScoreStore(db)
    offer = _offer("job-round-trip")
    fit = _fit(offer)

    store.put(fit)

    record = store.get("job-round-trip")
    assert record == OfferScoreRecord(
        linkedin_id="job-round-trip",
        status=OfferScoreStatus.SEEN,
        score=80,
        dimension_scores=uniform_dimension_scores(),
        explanation="Encaje razonable sin datos de contacto.",
        strengths=("Python",),
        unmet_requirements=("kubernetes",),
        explanation_status=ExplanationStatus.NOT_EVALUATED,
        explanation_fields=ExplanationFieldStatuses.uniform(
            ExplanationStatus.NOT_EVALUATED
        ),
        dimension_statuses=OfferDimensionStatuses.uniform(
            DimensionValueStatus.EVALUATED
        ),
        scoring_reliability=ScoringReliability.HIGH,
        scoring_fingerprint="",
    )
    assert store.seen_ids() == frozenset({"job-round-trip"})


def test_sqlite_upsert_replaces_previous_score(tmp_path: Path) -> None:
    db = tmp_path / "offer-scores.sqlite"
    store = SqliteOfferScoreStore(db)
    offer = _offer("job-upsert")

    store.put(_fit(offer, score=72))
    updated = build_offer_fit(
        offer=offer,
        score=88,
        dimension_scores=uniform_dimension_scores(stack_fit=95),
        explanation="Mejor encaje tras segunda pasada.",
        strengths=("Python", "FastAPI"),
        unmet_requirements=(),
        fit_threshold=70,
    )
    store.put(updated)

    record = store.get("job-upsert")
    assert record is not None
    assert record.score == 88
    assert record.explanation == "Mejor encaje tras segunda pasada."
    assert record.strengths == ("Python", "FastAPI")
    assert record.dimension_scores.stack_fit == 95
    assert store.seen_ids() == frozenset({"job-upsert"})


def test_store_does_not_write_description(tmp_path: Path) -> None:
    db = tmp_path / "offer-scores.sqlite"
    store = SqliteOfferScoreStore(db)
    offer = _offer("job-minimize")
    store.put(_fit(offer))

    with sqlite3.connect(db) as conn:
        columns = _table_columns(conn)
        assert "description" not in columns
        assert "contact" not in columns
        rows = conn.execute(
            """
            SELECT linkedin_id, status, score, explanation,
                   strengths, unmet_requirements
            FROM offer_scores
            """
        ).fetchall()

    assert len(rows) == 1
    blob = " ".join(str(cell) for cell in rows[0])
    assert _SECRET_DESCRIPTION not in blob
    assert _CONTACT_SNIPPET not in blob


def test_legacy_empty_excluded_migrates_to_detail_unreadable(tmp_path: Path) -> None:
    db = tmp_path / "offer-scores.sqlite"
    store = SqliteOfferScoreStore(db)
    store.record_exclusion("job-legacy", criteria_fingerprint="fp-test")
    record = store.get("job-legacy")
    assert record is not None
    assert record.status is OfferScoreStatus.EXCLUDED

    reopened = SqliteOfferScoreStore(db)
    migrated = reopened.get("job-legacy")
    assert migrated is not None
    assert migrated.status is OfferScoreStatus.DETAIL_UNREADABLE
    plan = reopened.collection_skip_plan(criteria_fingerprint="fp-test")
    assert "job-legacy" not in plan.all_ids()


def test_collection_skip_plan_keeps_scored_and_criteria_excluded(
    tmp_path: Path,
) -> None:
    db = tmp_path / "offer-scores.sqlite"
    store = SqliteOfferScoreStore(db)
    store.put(_fit(_offer("seen-job"), score=80))
    store.record_exclusion("criteria-job", criteria_fingerprint="fp-a")
    store.record_exclusion("other-fp", criteria_fingerprint="fp-b")

    plan = store.collection_skip_plan(criteria_fingerprint="fp-a")
    assert plan.scored == frozenset({"seen-job"})
    assert plan.excluded == frozenset({"criteria-job"})
    assert "other-fp" not in plan.all_ids()


def test_sqlite_memory_store_keeps_connection_until_released() -> None:
    store = SqliteOfferScoreStore(":memory:")
    offer = _offer("memory-live")
    store.put(_fit(offer))

    assert store.seen_ids() == frozenset({"memory-live"})
    record = store.get("memory-live")
    assert record is not None
    assert record.score == 80


def test_sqlite_write_failure_raises_technical_store_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = tmp_path / "offer-scores.sqlite"
    store = SqliteOfferScoreStore(db)
    offer = _offer("job-fail-store")
    memory = _Memory()
    secret_profile = "texto-secreto-perfil-no-en-error"

    def failing_put(fit: OfferFit) -> None:
        del fit
        raise sqlite3.OperationalError("simulated disk I/O error")

    monkeypatch.setattr(store, "put_all", lambda fits: failing_put(fits[0]))

    with pytest.raises(OfferScoreStoreError) as exc_info:
        score_offers(
            offers=(offer,),
            criteria=_criteria(),
            profile_text="Python mid remoto",
            score_store=store,
            offer_memory=memory,
        )

    assert isinstance(exc_info.value.__cause__, sqlite3.OperationalError)
    assert secret_profile not in exc_info.value.message
    assert _SECRET_DESCRIPTION not in exc_info.value.message
    assert memory.remember_calls == []
