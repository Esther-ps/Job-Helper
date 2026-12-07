"""Huella de puntuación incluye perfil y controla reevaluación."""

from __future__ import annotations

from tests.application.test_offer_scoring import (
    _PROFILE_GOOD,
    FakeFitExplainer,
    FakeOfferMemory,
    FakeOfferScoreStore,
    _card,
    _criteria,
)
from tests.uniform_dimension_scores import uniform_dimension_scores

from job_helper.application.offer_scoring import score_offers
from job_helper.domain.criteria_fingerprint import scoring_criteria_fingerprint
from job_helper.domain.offer_fit import build_offer_fit
from job_helper.domain.offer_scoring import score_offer


def test_scoring_fingerprint_changes_when_profile_competency_changes() -> None:
    criteria = _criteria()
    base = """## Experiencia

**Backend (mid):** APIs.

## Stack

### En aprendizaje

Python
"""
    altered = base.replace("Python", "Rust")
    assert scoring_criteria_fingerprint(
        criteria, profile_text=base
    ) != scoring_criteria_fingerprint(criteria, profile_text=altered)


def test_score_offers_rescores_when_profile_fingerprint_differs() -> None:
    criteria = _criteria()
    offer = _card("re-score")
    store = FakeOfferScoreStore()
    profile_old = _PROFILE_GOOD
    profile_new = profile_old.replace(
        "### En aprendizaje\n\nPython",
        "### En aprendizaje\n\nPython\n- Rust",
    )
    fp_old = scoring_criteria_fingerprint(criteria, profile_text=profile_old)
    prior = build_offer_fit(
        offer=offer,
        score=55,
        dimension_scores=uniform_dimension_scores(),
        explanation="texto antiguo",
        strengths=("viejo",),
        unmet_requirements=(),
        fit_threshold=70,
        scoring_fingerprint=fp_old,
    )
    store.put(prior)
    explainer = FakeFitExplainer()

    batch = score_offers(
        offers=(offer,),
        criteria=criteria,
        profile_text=profile_new,
        score_store=store,
        offer_memory=FakeOfferMemory(),
        fit_explainer=explainer,
    ).batch

    assert len(batch) == 1
    assert len(explainer.calls) == 1
    assert explainer.calls[0][0] == offer.linkedin_id
    assert (
        batch[0].score
        == score_offer(offer, criteria=criteria, profile_text=profile_new).total
    )


def test_score_offers_reuses_when_profile_unchanged() -> None:
    criteria = _criteria()
    offer = _card("stable")
    store = FakeOfferScoreStore()
    profile = _PROFILE_GOOD
    fp = scoring_criteria_fingerprint(criteria, profile_text=profile)
    prior = build_offer_fit(
        offer=offer,
        score=72,
        dimension_scores=uniform_dimension_scores(),
        explanation="ok",
        strengths=(),
        unmet_requirements=(),
        fit_threshold=70,
        scoring_fingerprint=fp,
    )
    store.put(prior)
    explainer = FakeFitExplainer()

    batch = score_offers(
        offers=(offer,),
        criteria=criteria,
        profile_text=profile,
        score_store=store,
        offer_memory=FakeOfferMemory(),
        fit_explainer=explainer,
    ).batch

    assert batch == ()
    assert explainer.calls == []
