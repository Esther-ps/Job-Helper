"""Relleno de snapshots desde recuperación."""

from __future__ import annotations

from datetime import datetime, timezone

from job_helper.application.offer_snapshot_backfill import (
    backfill_missing_offer_snapshots,
)
from job_helper.application.recovery_snapshot import (
    RecoveryOfferSnapshot,
    RecoverySelectionSnapshot,
)
from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.domain.offer_fit import (
    ExplanationStatus,
    OfferDimensionScores,
    build_offer_fit,
)
from job_helper.infrastructure.storage.offer_score_sqlite import SqliteOfferScoreStore


def test_backfill_writes_snapshot_from_recovery(tmp_path) -> None:
    db = tmp_path / "scores.sqlite"
    store = SqliteOfferScoreStore(db)
    offer = JobOffer(
        linkedin_id="999",
        title="Data engineer",
        company="Co",
        location="Madrid",
        modality=WorkModality.REMOTE,
        description="",
        salary_annual_eur=None,
        seniority="",
        contract_type="",
        sector="",
        url="https://example.test/999",
    )
    fit = build_offer_fit(
        offer=offer,
        score=44,
        dimension_scores=OfferDimensionScores(
            stack_fit=0,
            seniority=50,
            modality_and_location=50,
            salary=100,
            company_trust=50,
            company_size=50,
        ),
        scoring_fingerprint="fp1",
        explanation="",
        strengths=(),
        unmet_requirements=(),
        fit_threshold=60,
        explanation_status=ExplanationStatus.NOT_EVALUATED,
    )
    store.put(fit)
    import sqlite3

    conn = sqlite3.connect(str(db))
    conn.execute(
        "UPDATE offer_scores SET offer_snapshot = '' WHERE linkedin_id = ?",
        ("999",),
    )
    conn.commit()
    conn.close()
    assert not store.offer_snapshot_for("999")
    recovery = RecoverySelectionSnapshot(
        saved_at=datetime.now(timezone.utc),
        fit_threshold=60,
        offers=(
            RecoveryOfferSnapshot(
                linkedin_id="999",
                title="Data engineer",
                company="Co",
                location="Madrid",
                modality="remote",
                url="https://example.test/999",
                score=44,
                explanation_status=ExplanationStatus.NOT_EVALUATED,
            ),
        ),
    )
    n = backfill_missing_offer_snapshots(
        store,
        recovery=recovery,
        fit_threshold=60,
    )
    assert n == 1
    assert "Data engineer" in store.offer_snapshot_for("999")
