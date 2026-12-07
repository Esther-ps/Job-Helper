"""Regresiones del flujo de selección diaria (issue #22)."""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from tests.application.test_daily_offer_selection import FakeOfferScoreStore
from tests.uniform_dimension_scores import uniform_dimension_scores

from job_helper.application.daily_offer_selection import (
    format_daily_selection,
    run_daily_offer_selection,
)
from job_helper.application.daily_selection_recovery import (
    build_recovery_snapshot,
    mirror_recovery_json_from_store,
)
from job_helper.application.fit_explainer import FitExplanation
from job_helper.application.fit_explanation_sanitizer import sanitize_fit_explanation
from job_helper.application.offer_scoring import OfferScoreStoreError, score_offers
from job_helper.application.recovery_snapshot import RECOVERY_KEEP
from job_helper.application.run_brake import build_run_brake
from job_helper.application.run_lock import RunLockError
from job_helper.composition import OfferSourceMode, build_app
from job_helper.domain.criteria import Exclusions, SearchCriteria
from job_helper.domain.criteria_fingerprint import exclusion_criteria_fingerprint
from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.domain.offer_fit import (
    ExplanationFieldStatuses,
    ExplanationStatus,
    OfferScoreStatus,
    build_offer_fit,
)
from job_helper.infrastructure.ai.null_offer_memory import NullOfferMemory
from job_helper.infrastructure.storage.offer_score_sqlite import SqliteOfferScoreStore
from job_helper.infrastructure.storage.run_lock import FileRunLock


def _basic_card(linkedin_id: str, *, title: str = "Backend Developer") -> JobOffer:
    return JobOffer(
        linkedin_id=linkedin_id,
        title=title,
        company="Acme",
        location="Madrid",
        modality=WorkModality.REMOTE,
        description="Stack Python mid remoto.",
        salary_annual_eur=50_000,
        seniority="mid",
        contract_type="indefinido",
        sector="software",
        url=f"https://example.test/job/{linkedin_id}",
    )


@pytest.fixture
def regression_criteria():
    from tests.application.test_daily_offer_selection import _criteria

    return _criteria()


@pytest.fixture
def profile_text() -> str:
    return (
        """## Stack\n\n### En aprendizaje\n\nPython\n\n## Experiencia\n\nmid remoto\n"""
    )


def test_excluded_offer_skipped_on_second_run_without_opening(
    regression_criteria,
    profile_text: str,
    tmp_path: Path,
) -> None:
    criteria = regression_criteria.model_copy(
        update={
            "exclusions": Exclusions(
                title_words=("prácticas",),
                description_words=(),
                technologies=(),
                required_languages=(),
                seniority=(),
                companies=(),
                sectors=(),
                contract_types=(),
                locations=(),
            )
        }
    )
    store = SqliteOfferScoreStore(tmp_path / "scores.sqlite")
    fingerprint = exclusion_criteria_fingerprint(criteria)
    excluded = _basic_card("practicas", title="Oferta de prácticas")

    class Source:
        def __init__(self) -> None:
            self.open_calls: list[str] = []

        def list_cards(self, search: SearchCriteria) -> tuple[JobOffer, ...]:
            del search
            return (excluded,)

        def open_card(self, card: JobOffer, *, criteria) -> JobOffer:
            del criteria
            self.open_calls.append(card.linkedin_id)
            return card

    source = Source()
    brake = build_run_brake(
        _NoBlocker(),
        _MemoryLog(),
    )
    run_daily_offer_selection(
        criteria=criteria,
        profile_text=profile_text,
        source=source,
        score_store=store,
        offer_memory=NullOfferMemory(),
        brake=brake,
        fit_explainer=None,
        startup_sleep=lambda _seconds: None,
        between_steps=lambda: 0.0,
        step_sleep=lambda _seconds: None,
    )
    assert source.open_calls == []
    record = store.get("practicas")
    assert record is not None
    assert record.status is OfferScoreStatus.EXCLUDED
    assert record.criteria_fingerprint == fingerprint

    source2 = Source()
    run_daily_offer_selection(
        criteria=criteria,
        profile_text=profile_text,
        source=source2,
        score_store=store,
        offer_memory=NullOfferMemory(),
        brake=build_run_brake(_NoBlocker(), _MemoryLog()),
        fit_explainer=None,
        startup_sleep=lambda _seconds: None,
        between_steps=lambda: 0.0,
        step_sleep=lambda _seconds: None,
    )
    assert source2.open_calls == []


def test_excluded_offer_reconsidered_when_exclusions_change(
    regression_criteria,
    profile_text: str,
    tmp_path: Path,
) -> None:
    criteria = regression_criteria.model_copy(
        update={
            "exclusions": Exclusions(
                title_words=("prácticas",),
                description_words=(),
                technologies=(),
                required_languages=(),
                seniority=(),
                companies=(),
                sectors=(),
                contract_types=(),
                locations=(),
            )
        }
    )
    store = SqliteOfferScoreStore(tmp_path / "scores.sqlite")
    card = _basic_card("retry-me", title="Oferta de prácticas")

    class Source:
        def __init__(self) -> None:
            self.open_calls: list[str] = []

        def list_cards(self, search: SearchCriteria) -> tuple[JobOffer, ...]:
            del search
            return (card,)

        def open_card(self, card: JobOffer, *, criteria) -> JobOffer:
            del criteria
            self.open_calls.append(card.linkedin_id)
            return card

    source = Source()
    run_daily_offer_selection(
        criteria=criteria,
        profile_text=profile_text,
        source=source,
        score_store=store,
        offer_memory=NullOfferMemory(),
        brake=build_run_brake(_NoBlocker(), _MemoryLog()),
        fit_explainer=None,
        startup_sleep=lambda _seconds: None,
        between_steps=lambda: 0.0,
        step_sleep=lambda _seconds: None,
    )
    assert source.open_calls == []

    relaxed = criteria.model_copy(
        update={
            "exclusions": Exclusions(
                title_words=(),
                description_words=(),
                technologies=(),
                required_languages=(),
                seniority=(),
                companies=(),
                sectors=(),
                contract_types=(),
                locations=(),
            )
        }
    )
    source_relaxed = Source()
    run_daily_offer_selection(
        criteria=relaxed,
        profile_text=profile_text,
        source=source_relaxed,
        score_store=store,
        offer_memory=NullOfferMemory(),
        brake=build_run_brake(_NoBlocker(), _MemoryLog()),
        fit_explainer=None,
        startup_sleep=lambda _seconds: None,
        between_steps=lambda: 0.0,
        step_sleep=lambda _seconds: None,
    )
    assert source_relaxed.open_calls == ["retry-me"]


def test_put_all_failure_keeps_previous_put(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for path in (tmp_path / "scores.sqlite", ":memory:"):
        store = SqliteOfferScoreStore(path)
        first = build_offer_fit(
            offer=_basic_card("kept"),
            score=80,
            dimension_scores=uniform_dimension_scores(),
            explanation="",
            strengths=(),
            unmet_requirements=(),
            fit_threshold=70,
        )
        store.put(first)
        original_write = SqliteOfferScoreStore._write_fit

        def exploding_write(self, conn, fit):  # type: ignore[no-untyped-def]
            if fit.offer.linkedin_id == "boom":
                raise sqlite3.OperationalError("simulated batch failure")
            return original_write(self, conn, fit)

        monkeypatch.setattr(SqliteOfferScoreStore, "_write_fit", exploding_write)
        second = build_offer_fit(
            offer=_basic_card("boom"),
            score=70,
            dimension_scores=uniform_dimension_scores(),
            explanation="",
            strengths=(),
            unmet_requirements=(),
            fit_threshold=70,
        )
        with pytest.raises(sqlite3.OperationalError):
            store.put_all((second,))
        assert store.seen_ids() == frozenset({"kept"})
        assert store.get("boom") is None


def test_sanitizer_marks_rejected_and_partial_explanations() -> None:
    rejected = sanitize_fit_explanation(
        FitExplanation(
            explanation="Llama a hiring@secret.test",
            strengths=(),
            unmet_requirements=(),
        )
    )
    assert rejected.status is ExplanationStatus.REJECTED

    partial = sanitize_fit_explanation(
        FitExplanation(
            explanation="Encaje razonable sin copiar.",
            strengths=("hiring@secret.test",),
            unmet_requirements=("kubernetes",),
        )
    )
    assert partial.status is ExplanationStatus.PARTIALLY_REJECTED
    text = format_daily_selection(
        build_offer_fit(
            offer=_basic_card("fmt"),
            score=80,
            dimension_scores=uniform_dimension_scores(),
            explanation=partial.explanation,
            strengths=partial.strengths,
            unmet_requirements=partial.unmet_requirements,
            fit_threshold=70,
            explanation_status=partial.status,
            explanation_fields=partial.field_statuses,
        )
    )
    assert "kubernetes" in text
    assert "(descartada por validación)" in text


def test_concurrent_run_lock_blocks_second_acquire(tmp_path: Path) -> None:
    lock_path = tmp_path / "run.lock"
    first = FileRunLock(lock_path)
    second = FileRunLock(lock_path)
    first.acquire()
    try:
        with pytest.raises(RunLockError):
            second.acquire()
    finally:
        first.release()
    third = FileRunLock(lock_path)
    third.acquire()
    third.release()


def test_recovery_file_written_and_reloadable(
    tmp_path: Path,
    regression_criteria,
    profile_text: str,
) -> None:
    data_dir = tmp_path / "data"
    fixtures = Path(__file__).resolve().parents[1] / "fixtures" / "linkedin"
    app = build_app(
        criteria_path=tmp_path / "criteria.yaml",
        profile_path=tmp_path / "profile.md",
        data_dir=data_dir,
        offer_source_mode=OfferSourceMode.FILE,
        fixtures_root=fixtures,
    )
    tmp_path.joinpath("criteria.yaml").write_text(
        (
            Path(__file__).resolve().parents[1]
            / "fixtures"
            / "criteria-backend-madrid.yaml"
        ).read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    tmp_path.joinpath("profile.md").write_text(profile_text, encoding="utf-8")
    result = app.run_daily_selection()
    recovery_path = data_dir / "daily-selection-recovery.json"
    if result.has_offers:
        assert recovery_path.is_file()
        payload = json.loads(recovery_path.read_text(encoding="utf-8"))
        assert payload["offers"]
        recovered = app.load_recovered_selection()
        assert recovered is not None
        assert len(recovered.offers) == len(result.offers)


def test_recovery_persisted_in_sqlite_when_file_mirror_fails(
    tmp_path: Path,
    regression_criteria,
    profile_text: str,
) -> None:
    data_dir = tmp_path / "data"
    fixtures = Path(__file__).resolve().parents[1] / "fixtures" / "linkedin"
    app = build_app(
        criteria_path=tmp_path / "criteria.yaml",
        profile_path=tmp_path / "profile.md",
        data_dir=data_dir,
        offer_source_mode=OfferSourceMode.FILE,
        fixtures_root=fixtures,
    )
    tmp_path.joinpath("criteria.yaml").write_text(
        (
            Path(__file__).resolve().parents[1]
            / "fixtures"
            / "criteria-backend-madrid.yaml"
        ).read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    tmp_path.joinpath("profile.md").write_text(profile_text, encoding="utf-8")
    with patch(
        "job_helper.application.daily_offer_selection.mirror_recovery_json_from_store",
        side_effect=OSError("mirror failed"),
    ):
        result = app.run_daily_selection()
    if not result.has_offers:
        pytest.skip("sin ofertas en fixtures para esta comprobación")
    store = SqliteOfferScoreStore(data_dir / "offer-scores.sqlite")
    assert store.load_recovery_snapshot() is not None
    recovered = app.load_recovered_selection()
    assert recovered is not None
    assert len(recovered.offers) == len(result.offers)


def test_subprocess_cannot_acquire_run_lock_held_by_parent(tmp_path: Path) -> None:
    lock_path = tmp_path / "run.lock"
    holder = FileRunLock(lock_path)
    holder.acquire()
    try:
        lock_repr = repr(str(lock_path))
        script = f"""
from pathlib import Path
from job_helper.infrastructure.storage.run_lock import FileRunLock
from job_helper.application.run_lock import RunLockError

try:
    FileRunLock(Path({lock_repr})).acquire()
except RunLockError:
    raise SystemExit(0)
raise SystemExit(1)
"""
        repo_root = Path(__file__).resolve().parents[2]
        completed = subprocess.run(
            [sys.executable, "-c", script],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        assert completed.returncode == 0
    finally:
        holder.release()


def test_legacy_empty_explanation_not_reported_as_evaluated(tmp_path: Path) -> None:
    db = tmp_path / "scores.sqlite"
    with sqlite3.connect(db) as conn:
        conn.execute(
            """
            CREATE TABLE offer_scores (
                linkedin_id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                score INTEGER NOT NULL,
                dimension_scores TEXT NOT NULL,
                explanation TEXT NOT NULL,
                strengths TEXT NOT NULL,
                unmet_requirements TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                criteria_fingerprint TEXT NOT NULL DEFAULT '',
                explanation_status TEXT NOT NULL DEFAULT 'evaluated',
                explanation_fields TEXT NOT NULL DEFAULT '{}'
            )
            """
        )
        conn.execute(
            """
            INSERT INTO offer_scores (
                linkedin_id, status, score, dimension_scores, explanation,
                strengths, unmet_requirements, updated_at, explanation_status
            ) VALUES (
                'legacy', 'seen', 80, '{}', '', '[]', '[]',
                '2026-01-01T00:00:00+00:00', 'evaluated'
            )
            """
        )
        conn.commit()
    store = SqliteOfferScoreStore(db)
    record = store.get("legacy")
    assert record is not None
    assert record.explanation_status is ExplanationStatus.NOT_EVALUATED
    assert record.explanation_fields == ExplanationFieldStatuses.uniform(
        ExplanationStatus.NOT_EVALUATED
    )


def test_subsequent_run_with_empty_selection_keeps_pending_recovery(
    tmp_path: Path,
) -> None:
    store = SqliteOfferScoreStore(tmp_path / "scores.sqlite")
    fit = build_offer_fit(
        offer=_basic_card("pending"),
        score=80,
        dimension_scores=uniform_dimension_scores(),
        explanation="",
        strengths=(),
        unmet_requirements=(),
        fit_threshold=70,
    )
    snapshot = build_recovery_snapshot(offers=(fit,), fit_threshold=70)
    assert snapshot is not None
    store.put_all((), recovery=snapshot)

    follow_up = build_offer_fit(
        offer=_basic_card("other"),
        score=50,
        dimension_scores=uniform_dimension_scores(),
        explanation="",
        strengths=(),
        unmet_requirements=(),
        fit_threshold=70,
    )
    store.put_all((follow_up,), recovery=RECOVERY_KEEP)

    loaded = store.load_recovery_snapshot()
    assert loaded is not None
    assert len(loaded.offers) == 1
    assert loaded.offers[0].linkedin_id == "pending"


def test_json_mirror_matches_sqlite_after_persist(tmp_path: Path) -> None:
    store = SqliteOfferScoreStore(tmp_path / "scores.sqlite")
    fit = build_offer_fit(
        offer=_basic_card("mirror"),
        score=80,
        dimension_scores=uniform_dimension_scores(),
        explanation="",
        strengths=(),
        unmet_requirements=(),
        fit_threshold=70,
    )
    snapshot = build_recovery_snapshot(offers=(fit,), fit_threshold=70)
    assert snapshot is not None
    store.put_all((fit,), recovery=snapshot)
    json_path = tmp_path / "daily-selection-recovery.json"
    mirror_recovery_json_from_store(store, json_path)
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["offers"][0]["linkedin_id"] == "mirror"
    assert store.load_recovery_snapshot() is not None


def test_mem0_remember_runs_only_after_sqlite_persist(
    regression_criteria,
    profile_text: str,
) -> None:
    store = FakeOfferScoreStore(fail_put_on="boom")
    memory = _TrackingOfferMemory()

    class Source:
        def list_cards(self, search: SearchCriteria) -> tuple[JobOffer, ...]:
            del search
            return (_basic_card("boom"),)

        def open_card(self, card: JobOffer, *, criteria) -> JobOffer:
            del criteria
            return card

    brake = build_run_brake(_NoBlocker(), _MemoryLog())
    with pytest.raises(OfferScoreStoreError):
        run_daily_offer_selection(
            criteria=regression_criteria,
            profile_text=profile_text,
            source=Source(),
            score_store=store,
            offer_memory=memory,
            brake=brake,
            fit_explainer=None,
            startup_sleep=lambda _seconds: None,
            between_steps=lambda: 0.0,
            step_sleep=lambda _seconds: None,
        )
    assert memory.remember_calls == []


def test_lock_acquire_failure_closes_handle(tmp_path: Path, monkeypatch) -> None:
    lock_path = tmp_path / "run.lock"
    closes: list[int] = []
    original_close = os.close

    def tracking_close(fd: int) -> None:
        closes.append(fd)
        original_close(fd)

    monkeypatch.setattr(os, "close", tracking_close)

    def failing_write(fd, data: bytes) -> int:
        del fd, data
        raise OSError("simulated write failure")

    monkeypatch.setattr(os, "write", failing_write)

    lock = FileRunLock(lock_path)
    with pytest.raises(RunLockError):
        lock.acquire()
    assert lock._handle is None
    assert closes


def test_score_offers_survives_groq_explainer_failure(
    regression_criteria,
    profile_text: str,
    tmp_path: Path,
) -> None:
    store = SqliteOfferScoreStore(tmp_path / "scores.sqlite")

    class BrokenExplainer:
        def explain(self, offer, *, criteria, profile_text, score, **kwargs):
            del offer, criteria, profile_text, score
            raise RuntimeError("groq down")

    scored = score_offers(
        offers=(_basic_card("plain"),),
        criteria=regression_criteria,
        profile_text=profile_text,
        score_store=store,
        offer_memory=NullOfferMemory(),
        fit_explainer=BrokenExplainer(),
    )
    assert len(scored.above_threshold) == 1
    assert (
        scored.above_threshold[0].explanation_status
        is ExplanationStatus.GENERATION_FAILED
    )


class _TrackingOfferMemory:
    def __init__(self) -> None:
        self.remember_calls: list[str] = []

    def remember(self, fit) -> None:
        self.remember_calls.append(fit.offer.linkedin_id)

    def known_ids(self) -> frozenset[str]:
        return frozenset(self.remember_calls)


class _NoBlocker:
    def blocked(self) -> bool:
        return False

    def block(self, *, signal: str, when) -> None:
        del signal, when


class _MemoryLog:
    def __init__(self) -> None:
        self.entries = []

    def write(self, entry) -> None:
        self.entries.append(entry)
