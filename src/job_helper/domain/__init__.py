"""Capa de dominio: ofertas, criterios, exclusiones, presupuesto de volumen."""

from job_helper.domain.criteria import (
    Criteria,
    ExecutionLimits,
    RubricWeights,
    SearchCriteria,
    validate_rubric_weights,
)
from job_helper.domain.deduplication import deduplicate_offers
from job_helper.domain.errors import (
    CriteriaLoadError,
    DomainError,
    domain_error,
    fail,
)
from job_helper.domain.exclusions import ExclusionReason, OfferExclusion, find_exclusion
from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.domain.text_matching import contains_whole_phrase, normalize_text
from job_helper.domain.volume_budget import VolumeBudget

__all__ = [
    "Criteria",
    "CriteriaLoadError",
    "DomainError",
    "ExclusionReason",
    "ExecutionLimits",
    "JobOffer",
    "OfferExclusion",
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
    "validate_rubric_weights",
]
