"""Historial del snapshot visible sin mezclar shortlist."""

from __future__ import annotations

from datetime import datetime, timezone

from job_helper.application.daily_selection_recovery import (
    historical_offers_for_display,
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


def test_historical_includes_below_threshold(tmp_path) -> None:
    db = tmp_path / "scores.sqlite"
    store = SqliteOfferScoreStore(db)
    fit = build_offer_fit(
        offer=JobOffer(
            linkedin_id="1",
            title="Job",
            company="",
            location="",
            modality=WorkModality.UNKNOWN,
            description="",
            salary_annual_eur=None,
            seniority="",
            contract_type="",
            sector="",
            url="https://example.test/1",
        ),
        score=54,
        dimension_scores=OfferDimensionScores(
            stack_fit=5,
            seniority=50,
            modality_and_location=50,
            salary=100,
            company_trust=50,
            company_size=50,
        ),
        scoring_fingerprint="fp",
        explanation="",
        strengths=(),
        unmet_requirements=(),
        fit_threshold=60,
        explanation_status=ExplanationStatus.NOT_EVALUATED,
    )
    store.put(fit)
    snapshot = RecoverySelectionSnapshot(
        saved_at=datetime.now(timezone.utc),
        fit_threshold=60,
        offers=(
            RecoveryOfferSnapshot(
                linkedin_id="1",
                title="Job",
                company="",
                location="",
                modality="unknown",
                url="https://example.test/1",
                score=70,
                explanation_status=ExplanationStatus.NOT_EVALUATED,
            ),
        ),
    )
    history = historical_offers_for_display(store, snapshot=snapshot)
    assert len(history) == 1
    assert history[0].score == 54
