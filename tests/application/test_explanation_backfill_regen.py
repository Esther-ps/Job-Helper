"""Regeneración de explicaciones EVALUATED mal ancladas."""

from __future__ import annotations

from dataclasses import dataclass, field

from tests.application.test_offer_scoring import _PROFILE_GOOD, _criteria

from job_helper.application.explanation_backfill import backfill_pending_explanations
from job_helper.application.fit_explainer import FitExplainer, FitExplanation
from job_helper.application.offer_score_store import OfferScoreRecord
from job_helper.application.recovery_snapshot import RECOVERY_KEEP
from job_helper.domain.dimension_status import (
    DimensionValueStatus,
    OfferDimensionStatuses,
)
from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.domain.offer_fit import (
    ExplanationStatus,
    OfferDimensionScores,
    OfferFit,
    build_offer_fit,
)


class _StubExplainer(FitExplainer):
    def explain(
        self,
        offer: JobOffer,
        *,
        criteria,
        profile_text: str,
        score: int,
        dimension_scores=None,
        dimension_statuses=None,
    ) -> FitExplanation:
        del criteria, profile_text, dimension_scores, dimension_statuses
        return FitExplanation(
            explanation=(
                f"Ficha limitada; referencia de puntuación {score} para {offer.linkedin_id}."
            ),
            strengths=(),
            unmet_requirements=(),
        )


@dataclass
class _Store:
    _rows: dict[str, OfferFit] = field(default_factory=dict)

    def list_scored_records(self):
        return tuple(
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
            for fit in self._rows.values()
        )

    def get(self, linkedin_id: str) -> OfferScoreRecord | None:
        fit = self._rows.get(linkedin_id)
        if fit is None:
            return None
        return self.list_scored_records()[0]

    def offer_snapshot_for(self, linkedin_id: str) -> str:
        from job_helper.domain.offer_snapshot import snapshot_job_offer

        fit = self._rows.get(linkedin_id)
        return snapshot_job_offer(fit.offer) if fit else ""

    def put(self, fit: OfferFit) -> None:
        self._rows[fit.offer.linkedin_id] = fit

    def put_all(self, fits: tuple[OfferFit, ...], *, recovery=RECOVERY_KEEP) -> None:
        del recovery
        for fit in fits:
            self.put(fit)


def test_backfill_regenerates_evaluated_when_grounding_fails() -> None:
    criteria = _criteria()
    store = _Store()
    offer = JobOffer(
        linkedin_id="x1",
        title="Graduate software engineer",
        company="",
        location="",
        modality=WorkModality.UNKNOWN,
        description="",
        salary_annual_eur=None,
        seniority="",
        contract_type="",
        sector="",
        url="https://example.test/x1",
    )
    dims = OfferDimensionScores(
        stack_fit=0,
        seniority=50,
        modality_and_location=50,
        salary=100,
        company_trust=50,
        company_size=50,
    )
    statuses = OfferDimensionStatuses.uniform(DimensionValueStatus.UNKNOWN)
    statuses = statuses.model_copy(
        update={"stack_fit": DimensionValueStatus.EVALUATED},
    )
    fit = build_offer_fit(
        offer=offer,
        score=54,
        dimension_scores=dims,
        dimension_statuses=statuses,
        scoring_fingerprint="old-fingerprint",
        explanation="Compatible con Python, TypeScript y Node.js.",
        strengths=("Perfil junior",),
        unmet_requirements=(),
        fit_threshold=60,
        explanation_status=ExplanationStatus.EVALUATED,
    )
    store.put(fit)
    updated = backfill_pending_explanations(
        score_store=store,
        criteria=criteria,
        profile_text=_PROFILE_GOOD,
        fit_explainer=_StubExplainer(),
    )
    assert len(updated) == 1
    assert "Python" not in updated[0].explanation
    assert updated[0].explanation_status is ExplanationStatus.EVALUATED
