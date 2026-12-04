"""Persistencia SQLite de puntuaciones por oferta (sin descripción ni contacto)."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from job_helper.application.offer_score_store import OfferScoreRecord
from job_helper.domain.offer_fit import OfferFit, OfferScoreStatus

_SCHEMA = """
CREATE TABLE IF NOT EXISTS offer_scores (
    linkedin_id TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    score INTEGER NOT NULL,
    explanation TEXT NOT NULL,
    strengths TEXT NOT NULL,
    unmet_requirements TEXT NOT NULL,
    updated_at TEXT NOT NULL
)
"""


class SqliteOfferScoreStore:
    """Almacén local de ids vistos o descartados con su última puntuación."""

    def __init__(self, path: str | Path = "data/offer-scores.sqlite") -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    def get(self, linkedin_id: str) -> OfferScoreRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT status, score, explanation, strengths, unmet_requirements
                FROM offer_scores
                WHERE linkedin_id = ?
                """,
                (linkedin_id,),
            ).fetchone()
        if row is None:
            return None
        status_raw, score, explanation, strengths_raw, unmet_raw = row
        return OfferScoreRecord(
            linkedin_id=linkedin_id,
            status=OfferScoreStatus(status_raw),
            score=score,
            explanation=explanation,
            strengths=tuple(json.loads(strengths_raw)),
            unmet_requirements=tuple(json.loads(unmet_raw)),
        )

    def put(self, fit: OfferFit) -> None:
        updated_at = _iso_utc(datetime.now(timezone.utc))
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO offer_scores (
                    linkedin_id,
                    status,
                    score,
                    explanation,
                    strengths,
                    unmet_requirements,
                    updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(linkedin_id) DO UPDATE SET
                    status = excluded.status,
                    score = excluded.score,
                    explanation = excluded.explanation,
                    strengths = excluded.strengths,
                    unmet_requirements = excluded.unmet_requirements,
                    updated_at = excluded.updated_at
                """,
                (
                    fit.offer.linkedin_id,
                    fit.status.value,
                    fit.score,
                    fit.explanation,
                    json.dumps(list(fit.strengths), ensure_ascii=False),
                    json.dumps(list(fit.unmet_requirements), ensure_ascii=False),
                    updated_at,
                ),
            )

    def seen_ids(self) -> frozenset[str]:
        with self._connect() as conn:
            rows = conn.execute("SELECT linkedin_id FROM offer_scores").fetchall()
        return frozenset(row[0] for row in rows)

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._path)


def _iso_utc(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()
