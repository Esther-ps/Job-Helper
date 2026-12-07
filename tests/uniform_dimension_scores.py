"""Puntuaciones por dimensión de prueba."""

from __future__ import annotations

from job_helper.domain.offer_fit import OfferDimensionScores


def uniform_dimension_scores(**overrides: int) -> OfferDimensionScores:
    values = {
        "stack_fit": 80,
        "seniority": 100,
        "modality_and_location": 100,
        "salary": 100,
        "company_trust": 100,
        "company_size": 100,
    }
    values.update(overrides)
    return OfferDimensionScores(**values)
