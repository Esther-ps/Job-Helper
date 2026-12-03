"""Oferta de empleo (valor inmutable del dominio)."""

from __future__ import annotations

from enum import StrEnum

from job_helper.domain.model import DomainModel


class WorkModality(StrEnum):
    REMOTE = "remote"
    HYBRID = "hybrid"
    ONSITE = "onsite"
    UNKNOWN = "unknown"


class JobOffer(DomainModel):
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
