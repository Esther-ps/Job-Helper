"""Oferta de empleo (valor inmutable del dominio)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class WorkModality(StrEnum):
    REMOTE = "remote"
    HYBRID = "hybrid"
    ONSITE = "onsite"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class JobOffer:
    linkedin_id: str
    title: str
    company: str
    location: str
    modality: WorkModality
    description: str
    salary_annual_eur: int | None
    seniority: str
    contract_type: str
    sector: str
    url: str
