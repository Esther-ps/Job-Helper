"""Capa de dominio: ofertas, criterios, exclusiones, presupuesto de volumen."""

from job_helper.domain.criteria import (
    Criteria,
    ExecutionLimits,
    RubricWeights,
    SearchCriteria,
    validate_rubric_weights,
)
from job_helper.domain.deduplication import deduplicate_offers
from job_helper.domain.exclusions import ExclusionReason, OfferExclusion, find_exclusion
from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.domain.offer_fit import (
    OfferFit,
    OfferScoreStatus,
    build_offer_fit,
    filter_by_fit_threshold,
    sort_by_score_desc,
    validate_fit_score,
)
from job_helper.domain.offer_scoring import score_offer
from job_helper.domain.text_matching import contains_whole_phrase, normalize_text
from job_helper.domain.volume_budget import VolumeBudget
from job_helper.shared.errors import (
    CriteriaLoadError,
    DomainError,
    ProfileLoadError,
    domain_error,
    fail,
)

__all__ = [
    "Criteria",
    "CriteriaLoadError",
    "DomainError",
    "ExclusionReason",
    "ExecutionLimits",
    "JobOffer",
    "OfferExclusion",
    "OfferFit",
    "OfferScoreStatus",
    "ProfileLoadError",
    "build_offer_fit",
    "filter_by_fit_threshold",
    "sort_by_score_desc",
    "validate_fit_score",
    "RubricWeights",
    "SearchCriteria",
    "VolumeBudget",
    "WorkModality",
    "contains_whole_phrase",
    "deduplicate_offers",
    "domain_error",
    "fail",
    "find_exclusion",
    "normalize_text",
    "score_offer",
    "validate_rubric_weights",
]
