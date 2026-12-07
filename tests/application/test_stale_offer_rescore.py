"""Re-puntuación local de ofertas con huella obsoleta."""

from __future__ import annotations

from tests.application.test_offer_scoring import _PROFILE_GOOD, _criteria
from tests.uniform_dimension_scores import uniform_dimension_scores

from job_helper.application.stale_offer_rescore import rescore_stale_offers
from job_helper.domain.criteria_fingerprint import scoring_criteria_fingerprint
from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.domain.offer_fit import build_offer_fit
from job_helper.domain.offer_snapshot import snapshot_job_offer
from job_helper.infrastructure.storage.offer_score_sqlite import SqliteOfferScoreStore


def _offer(linkedin_id: str) -> JobOffer:
    return JobOffer(
        linkedin_id=linkedin_id,
        title="Ingeniero - 100% TELETRABAJO",
        company="",
        location="",
        modality=WorkModality.UNKNOWN,
        description="Python backend.",
        salary_annual_eur=None,
        seniority="junior",
        contract_type="",
        sector="",
        url=f"https://example.test/job/{linkedin_id}",
    )


def test_rescore_stale_offer_without_linkedin() -> None:
    store = SqliteOfferScoreStore(":memory:")
    criteria = _criteria()
    offer = _offer("legacy-1")
    profile = _PROFILE_GOOD
    old_fp = "deadbeef00000000"
    fit = build_offer_fit(
        offer=offer,
        score=70,
        dimension_scores=uniform_dimension_scores(),
        explanation="",
        strengths=(),
        unmet_requirements=(),
        fit_threshold=70,
        scoring_fingerprint=old_fp,
    )
    store.put(fit)
    conn = store._memory_conn  # type: ignore[attr-defined]
    conn.execute(
        "UPDATE offer_scores SET offer_snapshot = ? WHERE linkedin_id = ?",
        (snapshot_job_offer(offer), offer.linkedin_id),
    )
    conn.commit()

    batch = rescore_stale_offers(
        score_store=store,
        criteria=criteria,
        profile_text=profile,
        fit_explainer=None,
    )
    assert len(batch) == 1
    store.put_all(batch)
    current_fp = scoring_criteria_fingerprint(criteria, profile_text=profile)
    record = store.get("legacy-1")
    assert record is not None
    assert record.scoring_fingerprint == current_fp
    assert record.score == batch[0].score
    assert batch[0].offer.modality is WorkModality.REMOTE
