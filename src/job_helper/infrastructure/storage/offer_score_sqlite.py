"""Persistencia SQLite de puntuaciones por oferta (sin descripción ni contacto)."""

from __future__ import annotations

import json
import sqlite3
from contextlib import AbstractContextManager
from datetime import datetime, timezone
from pathlib import Path

from job_helper.application.offer_score_store import OfferScoreRecord
from job_helper.domain.offer_fit import OfferDimensionScores, OfferFit, OfferScoreStatus

_SCHEMA = """
CREATE TABLE IF NOT EXISTS offer_scores (
    linkedin_id TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    score INTEGER NOT NULL,
    dimension_scores TEXT NOT NULL,
    explanation TEXT NOT NULL,
    strengths TEXT NOT NULL,
    unmet_requirements TEXT NOT NULL,
    updated_at TEXT NOT NULL
)
"""


class _PersistentConnection(AbstractContextManager[sqlite3.Connection]):
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def __enter__(self) -> sqlite3.Connection:
        return self._conn

    def __exit__(self, *_args: object) -> bool:
        return False


class SqliteOfferScoreStore:
    """Almacén local de ids vistos o descartados con su última puntuación."""

    def __init__(self, path: str | Path = "data/offer-scores.sqlite") -> None:
        path_str = str(path)
        self._use_persistent_memory = path_str == ":memory:"
        if self._use_persistent_memory:
            self._memory_conn = sqlite3.connect(
                ":memory:",
                check_same_thread=False,
            )
            self._init_schema(self._memory_conn)
            return
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self._path) as conn:
            self._init_schema(conn)

    def get(self, linkedin_id: str) -> OfferScoreRecord | None:
        with self._connection() as conn:
            row = conn.execute(
                """
                SELECT status, score, dimension_scores, explanation,
                       strengths, unmet_requirements
                FROM offer_scores
                WHERE linkedin_id = ?
                """,
                (linkedin_id,),
            ).fetchone()
        if row is None:
            return None
        (
            status_raw,
            score,
            dimension_raw,
            explanation,
            strengths_raw,
            unmet_raw,
        ) = row
        return OfferScoreRecord(
            linkedin_id=linkedin_id,
            status=OfferScoreStatus(status_raw),
            score=score,
            dimension_scores=_decode_dimension_scores(dimension_raw),
            explanation=explanation,
            strengths=tuple(json.loads(strengths_raw)),
            unmet_requirements=tuple(json.loads(unmet_raw)),
        )

    def put(self, fit: OfferFit) -> None:
        updated_at = _iso_utc(datetime.now(timezone.utc))
        dimension_blob = json.dumps(
            fit.dimension_scores.model_dump(),
            ensure_ascii=False,
        )
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO offer_scores (
                    linkedin_id,
                    status,
                    score,
                    dimension_scores,
                    explanation,
                    strengths,
                    unmet_requirements,
                    updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(linkedin_id) DO UPDATE SET
                    status = excluded.status,
                    score = excluded.score,
                    dimension_scores = excluded.dimension_scores,
                    explanation = excluded.explanation,
                    strengths = excluded.strengths,
                    unmet_requirements = excluded.unmet_requirements,
                    updated_at = excluded.updated_at
                """,
                (
                    fit.offer.linkedin_id,
                    fit.status.value,
                    fit.score,
                    dimension_blob,
                    fit.explanation,
                    json.dumps(list(fit.strengths), ensure_ascii=False),
                    json.dumps(list(fit.unmet_requirements), ensure_ascii=False),
                    updated_at,
                ),
            )

    def put_all(self, fits: tuple[OfferFit, ...]) -> None:
        if not fits:
            return
        updated_at = _iso_utc(datetime.now(timezone.utc))
        with self._connection() as conn:
            try:
                conn.execute("BEGIN IMMEDIATE")
                for fit in fits:
                    dimension_blob = json.dumps(
                        fit.dimension_scores.model_dump(),
                        ensure_ascii=False,
                    )
                    conn.execute(
                        """
                        INSERT INTO offer_scores (
                            linkedin_id,
                            status,
                            score,
                            dimension_scores,
                            explanation,
                            strengths,
                            unmet_requirements,
                            updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(linkedin_id) DO UPDATE SET
                            status = excluded.status,
                            score = excluded.score,
                            dimension_scores = excluded.dimension_scores,
                            explanation = excluded.explanation,
                            strengths = excluded.strengths,
                            unmet_requirements = excluded.unmet_requirements,
                            updated_at = excluded.updated_at
                        """,
                        (
                            fit.offer.linkedin_id,
                            fit.status.value,
                            fit.score,
                            dimension_blob,
                            fit.explanation,
                            json.dumps(list(fit.strengths), ensure_ascii=False),
                            json.dumps(
                                list(fit.unmet_requirements), ensure_ascii=False
                            ),
                            updated_at,
                        ),
                    )
                conn.commit()
            except Exception:
                conn.rollback()
                raise

    def seen_ids(self) -> frozenset[str]:
        with self._connection() as conn:
            rows = conn.execute("SELECT linkedin_id FROM offer_scores").fetchall()
        return frozenset(row[0] for row in rows)

    def _connection(self) -> AbstractContextManager[sqlite3.Connection]:
        if self._use_persistent_memory:
            return _PersistentConnection(self._memory_conn)
        return sqlite3.connect(self._path)

    def _init_schema(self, conn: sqlite3.Connection) -> None:
        conn.executescript(_SCHEMA)
        _ensure_dimension_scores_column(conn)


def _ensure_dimension_scores_column(conn: sqlite3.Connection) -> None:
    columns = {row[1] for row in conn.execute("PRAGMA table_info(offer_scores)")}
    if "dimension_scores" in columns:
        return
    conn.execute(
        """
        ALTER TABLE offer_scores
        ADD COLUMN dimension_scores TEXT NOT NULL DEFAULT '{}'
        """
    )


def _decode_dimension_scores(raw: str) -> OfferDimensionScores:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        data = {}
    if not isinstance(data, dict) or not data:
        return OfferDimensionScores(
            stack_fit=0,
            seniority=0,
            modality_and_location=0,
            salary=0,
            company_trust=0,
            company_size=0,
        )
    return OfferDimensionScores.model_validate(data)


def _iso_utc(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()
