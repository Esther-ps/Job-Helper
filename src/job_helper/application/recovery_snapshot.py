"""Metadatos mínimos de recuperación de selección diaria (sin descripciones)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from job_helper.domain.model import DomainModel
from job_helper.domain.offer_fit import ExplanationStatus


@dataclass(frozen=True, slots=True)
class RecoveryKeep:
    """No modifica la fila de recuperación en SQLite."""


RECOVERY_KEEP = RecoveryKeep()


class RecoveryOfferSnapshot(DomainModel):
    linkedin_id: str
    title: str
    company: str
    location: str
    modality: str
    url: str
    score: int
    explanation_status: ExplanationStatus


class RecoverySelectionSnapshot(DomainModel):
    saved_at: datetime
    fit_threshold: int
    offers: tuple[RecoveryOfferSnapshot, ...]
