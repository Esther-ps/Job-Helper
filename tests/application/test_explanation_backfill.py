"""Backfill de explicaciones Groq sin re-puntuar."""

from __future__ import annotations

from dataclasses import dataclass, field

from tests.application.test_offer_scoring import _PROFILE_GOOD, _criteria

from job_helper.application.explanation_backfill import backfill_pending_explanations
from job_helper.application.fit_explainer import FitExplainer, FitExplanation
from job_helper.application.offer_score_store import OfferScoreRecord
from job_helper.application.recovery_snapshot import RECOVERY_KEEP
from job_helper.domain.criteria import Criteria
from job_helper.domain.criteria_fingerprint import scoring_criteria_fingerprint
from job_helper.domain.dimension_status import (
    DimensionValueStatus,
    OfferDimensionStatuses,
    ScoringReliability,
)
from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.domain.offer_fit import (
    ExplanationStatus,
    OfferDimensionScores,
    OfferFit,
    build_offer_fit,
)
from job_helper.infrastructure.storage.offer_score_sqlite import SqliteOfferScoreStore


class _StubExplainer(FitExplainer):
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
        del criteria, profile_text, score, dimension_scores, dimension_statuses
        return FitExplanation(
            explanation=f"Ok para {offer.linkedin_id}",
            strengths=("Encaje",),
            unmet_requirements=(),
        )


@dataclass
class _MemoryStore:
    _rows: dict[str, OfferFit] = field(default_factory=dict)
    _fp: str = "fp-test"

    def list_scored_records(self):
        out = []
        for fit in self._rows.values():
            out.append(
                OfferScoreRecord(
                    linkedin_id=fit.offer.linkedin_id,
                    status=fit.status,
                    score=fit.score,
                    dimension_scores=fit.dimension_scores,
                    explanation=fit.explanation,
                    strengths=fit.strengths,
                    unmet_requirements=fit.unmet_requirements,
                    explanation_status=fit.explanation_status,
                    explanation_fields=fit.explanation_fields,
                    dimension_statuses=fit.dimension_statuses,
                    scoring_reliability=fit.scoring_reliability,
                    scoring_fingerprint=fit.scoring_fingerprint,
                )
            )
        return tuple(out)

    def get(self, linkedin_id: str) -> OfferScoreRecord | None:
        fit = self._rows.get(linkedin_id)
        if fit is None:
            return None
        return OfferScoreRecord(
            linkedin_id=fit.offer.linkedin_id,
            status=fit.status,
            score=fit.score,
            dimension_scores=fit.dimension_scores,
            explanation=fit.explanation,
            strengths=fit.strengths,
            unmet_requirements=fit.unmet_requirements,
            explanation_status=fit.explanation_status,
            explanation_fields=fit.explanation_fields,
            dimension_statuses=fit.dimension_statuses,
            scoring_reliability=fit.scoring_reliability,
            scoring_fingerprint=fit.scoring_fingerprint,
        )

    def offer_snapshot_for(self, linkedin_id: str) -> str:
        fit = self._rows.get(linkedin_id)
        if fit is None:
            return ""
        from job_helper.domain.offer_snapshot import snapshot_job_offer

        return snapshot_job_offer(fit.offer)

    def put(self, fit: OfferFit) -> None:
        self._rows[fit.offer.linkedin_id] = fit

    def put_all(self, fits: tuple[OfferFit, ...], *, recovery=RECOVERY_KEEP) -> None:
        del recovery
        for fit in fits:
            self.put(fit)


def _offer(lid: str) -> JobOffer:
    return JobOffer(
        linkedin_id=lid,
        title="Python developer",
        company="Acme",
        location="Madrid",
        modality=WorkModality.HYBRID,
        description="Python and APIs",
        salary_annual_eur=None,
        seniority="mid",
        contract_type="",
        sector="",
        url="https://example.test/job",
    )


def test_backfill_updates_without_rescore() -> None:
    criteria = _criteria()
    profile_text = _PROFILE_GOOD
    store = _MemoryStore()
    fp = scoring_criteria_fingerprint(criteria, profile_text=profile_text)
    fit = build_offer_fit(
        offer=_offer("111"),
        score=55,
        dimension_scores=OfferDimensionScores(
            stack_fit=50,
            seniority=50,
            modality_and_location=50,
            salary=100,
            company_trust=50,
            company_size=50,
        ),
        dimension_statuses=OfferDimensionStatuses.uniform(
            DimensionValueStatus.EVALUATED
        ),
        scoring_reliability=ScoringReliability.HIGH,
        scoring_fingerprint=fp,
        explanation="",
        strengths=(),
        unmet_requirements=(),
        fit_threshold=60,
        explanation_status=ExplanationStatus.NOT_EVALUATED,
    )
    store.put(fit)
    updated = backfill_pending_explanations(
        score_store=store,
        criteria=criteria,
        profile_text=profile_text,
        fit_explainer=_StubExplainer(),
    )
    assert len(updated) == 1
    assert updated[0].score == 55
    assert updated[0].explanation_status is ExplanationStatus.EVALUATED
    assert "111" in updated[0].explanation


def test_sqlite_preserves_snapshot_on_empty_write(tmp_path) -> None:
    store = SqliteOfferScoreStore(tmp_path / "scores.sqlite")
    offer = _offer("222")
    fit = build_offer_fit(
        offer=offer,
        score=40,
        dimension_scores=OfferDimensionScores(
            stack_fit=10,
            seniority=50,
            modality_and_location=50,
            salary=100,
            company_trust=50,
            company_size=50,
        ),
        scoring_reliability=ScoringReliability.LIMITED,
        scoring_fingerprint="abc",
        explanation="",
        strengths=(),
        unmet_requirements=(),
        fit_threshold=60,
        explanation_status=ExplanationStatus.NOT_EVALUATED,
    )
    store.put(fit)
    assert store.offer_snapshot_for("222")
    bare = build_offer_fit(
        offer=JobOffer(
            linkedin_id="222",
            title="",
            company="",
            location="",
            modality=WorkModality.UNKNOWN,
            description="",
            salary_annual_eur=None,
            seniority="",
            contract_type="",
            sector="",
            url="",
        ),
        score=40,
        dimension_scores=fit.dimension_scores,
        scoring_reliability=fit.scoring_reliability,
        scoring_fingerprint="abc",
        explanation="nueva",
        strengths=(),
        unmet_requirements=(),
        fit_threshold=60,
        explanation_status=ExplanationStatus.EVALUATED,
    )
    store.put(bare)
    snap = store.offer_snapshot_for("222")
    assert "Python developer" in snap
