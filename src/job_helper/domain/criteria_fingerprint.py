"""Huella estable de criterios que afectan a exclusiones de ofertas."""

from __future__ import annotations

import hashlib
import json

from job_helper.domain.criteria import Criteria


def exclusion_criteria_fingerprint(criteria: Criteria) -> str:
    """Devuelve una huella que cambia cuando cambian las reglas de exclusión."""
    payload = json.dumps(
        criteria.exclusions.model_dump(mode="json"),
        sort_keys=True,
        ensure_ascii=False,
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return digest[:16]
