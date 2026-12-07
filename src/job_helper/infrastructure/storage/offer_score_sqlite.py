"""Persistencia SQLite de puntuaciones por oferta (sin descripción ni contacto)."""

from __future__ import annotations

import json
import sqlite3
from contextlib import AbstractContextManager
from datetime import datetime, timezone
from pathlib import Path

from job_helper.application.collection_skip import CollectionSkipPlan
from job_helper.application.offer_score_store import OfferScoreRecord
from job_helper.application.recovery_snapshot import (
    RECOVERY_KEEP,
    RecoveryKeep,
    RecoverySelectionSnapshot,
)
from job_helper.domain.dimension_status import (
    DimensionValueStatus,
    OfferDimensionStatuses,
    ScoringReliability,
)
from job_helper.domain.offer_fit import (
    ExplanationFieldStatuses,
    ExplanationStatus,
    OfferDimensionScores,
    OfferFit,
    OfferScoreStatus,
)
from job_helper.domain.offer_snapshot import snapshot_job_offer

_SCHEMA = """
CREATE TABLE IF NOT EXISTS offer_scores (
    linkedin_id TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    score INTEGER NOT NULL,
    dimension_scores TEXT NOT NULL,
    explanation TEXT NOT NULL,
    strengths TEXT NOT NULL,
    unmet_requirements TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    criteria_fingerprint TEXT NOT NULL DEFAULT '',
    explanation_status TEXT NOT NULL DEFAULT 'not_evaluated',
    explanation_fields TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS daily_selection_recovery (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    payload TEXT NOT NULL,
    updated_at TEXT NOT NULL
)
"""

_SCORED_STATUSES = frozenset(
    {OfferScoreStatus.SEEN.value, OfferScoreStatus.DISCARDED.value}
)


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
                       strengths, unmet_requirements, criteria_fingerprint,
                       explanation_status, explanation_fields,
                       dimension_statuses, scoring_reliability, scoring_fingerprint,
                       offer_snapshot
                FROM offer_scores
                WHERE linkedin_id = ?
                """,
                (linkedin_id,),
            ).fetchone()
        if row is None:
            return None
        return _row_to_record(linkedin_id, row)

    def put(self, fit: OfferFit) -> None:
        with self._connection() as conn:
            self._write_fit(conn, fit)
            conn.commit()

    def put_all(
        self,
        fits: tuple[OfferFit, ...],
        *,
        recovery: RecoverySelectionSnapshot | RecoveryKeep = RECOVERY_KEEP,
    ) -> None:
        if not fits and isinstance(recovery, RecoveryKeep):
            return
        with self._connection() as conn:
            try:
                conn.execute("BEGIN IMMEDIATE")
                for fit in fits:
                    self._write_fit(conn, fit)
                self._write_recovery(conn, recovery)
                conn.commit()
            except Exception:
                conn.rollback()
                raise

    def load_recovery_snapshot(self) -> RecoverySelectionSnapshot | None:
        with self._connection() as conn:
            row = conn.execute(
                """
                SELECT payload
                FROM daily_selection_recovery
                WHERE id = 1
                """
            ).fetchone()
        if row is None:
            return None
        try:
            data = json.loads(str(row[0]))
        except json.JSONDecodeError:
            return None
        if not isinstance(data, dict):
            return None
        try:
            return RecoverySelectionSnapshot.model_validate(data)
        except ValueError:
            return None

    def record_exclusion(
        self,
        linkedin_id: str,
        *,
        criteria_fingerprint: str,
    ) -> None:
        existing = self.get(linkedin_id)
        if existing is not None and existing.status in {
            OfferScoreStatus.SEEN,
            OfferScoreStatus.DISCARDED,
        }:
            return
        updated_at = _iso_utc(datetime.now(timezone.utc))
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
                    updated_at,
                    criteria_fingerprint,
                    explanation_status
                ) VALUES (?, ?, 0, '{}', '', '[]', '[]', ?, ?, ?)
                ON CONFLICT(linkedin_id) DO UPDATE SET
                    status = excluded.status,
                    score = 0,
                    dimension_scores = '{}',
                    explanation = '',
                    strengths = '[]',
                    unmet_requirements = '[]',
                    updated_at = excluded.updated_at,
                    criteria_fingerprint = excluded.criteria_fingerprint,
                    explanation_status = excluded.explanation_status
                """,
                (
                    linkedin_id,
                    OfferScoreStatus.EXCLUDED.value,
                    updated_at,
                    criteria_fingerprint,
                    ExplanationStatus.NOT_EVALUATED.value,
                ),
            )
            conn.commit()

    def scored_ids_for_fingerprint(self, scoring_fingerprint: str) -> frozenset[str]:
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT linkedin_id
                FROM offer_scores
                WHERE status IN (?, ?)
                  AND scoring_fingerprint = ?
                """,
                (
                    OfferScoreStatus.SEEN.value,
                    OfferScoreStatus.DISCARDED.value,
                    scoring_fingerprint,
                ),
            ).fetchall()
        return frozenset(str(row[0]) for row in rows)

    def collection_skip_plan(
        self,
        *,
        criteria_fingerprint: str,
        scoring_fingerprint: str = "",
    ) -> CollectionSkipPlan:
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT linkedin_id, status, criteria_fingerprint, scoring_fingerprint
                FROM offer_scores
                """
            ).fetchall()
        scored: set[str] = set()
        excluded: set[str] = set()
        for linkedin_id, status, fingerprint, scoring_fp in rows:
            if status in _SCORED_STATUSES:
                if scoring_fingerprint and str(scoring_fp or "") != scoring_fingerprint:
                    continue
                scored.add(str(linkedin_id))
                continue
            if (
                status == OfferScoreStatus.EXCLUDED.value
                and fingerprint == criteria_fingerprint
            ):
                excluded.add(linkedin_id)
        return CollectionSkipPlan(
            scored=frozenset(scored),
            excluded=frozenset(excluded),
        )

    def seen_ids(self) -> frozenset[str]:
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT linkedin_id
                FROM offer_scores
                WHERE status IN (?, ?)
                """,
                (
                    OfferScoreStatus.SEEN.value,
                    OfferScoreStatus.DISCARDED.value,
                ),
            ).fetchall()
        return frozenset(row[0] for row in rows)

    def _connection(self) -> AbstractContextManager[sqlite3.Connection]:
        if self._use_persistent_memory:
            return _PersistentConnection(self._memory_conn)
        return sqlite3.connect(self._path)

    def _write_fit(self, conn: sqlite3.Connection, fit: OfferFit) -> None:
        updated_at = _iso_utc(datetime.now(timezone.utc))
        dimension_blob = json.dumps(
            fit.dimension_scores.model_dump(),
            ensure_ascii=False,
        )
        status_blob = json.dumps(
            fit.dimension_statuses.model_dump(mode="json"),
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
                updated_at,
                criteria_fingerprint,
                explanation_status,
                explanation_fields,
                dimension_statuses,
                scoring_reliability,
                scoring_fingerprint,
                offer_snapshot
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, '', ?, ?, ?, ?, ?, ?)
            ON CONFLICT(linkedin_id) DO UPDATE SET
                status = excluded.status,
                score = excluded.score,
                dimension_scores = excluded.dimension_scores,
                explanation = excluded.explanation,
                strengths = excluded.strengths,
                unmet_requirements = excluded.unmet_requirements,
                updated_at = excluded.updated_at,
                explanation_status = excluded.explanation_status,
                explanation_fields = excluded.explanation_fields,
                dimension_statuses = excluded.dimension_statuses,
                scoring_reliability = excluded.scoring_reliability,
                scoring_fingerprint = excluded.scoring_fingerprint,
                offer_snapshot = CASE
                    WHEN excluded.offer_snapshot != ''
                     AND (
                        length(trim(json_extract(
                            excluded.offer_snapshot, '$.title'
                        ))) > 0
                        OR length(trim(json_extract(
                            excluded.offer_snapshot, '$.description'
                        ))) > 0
                     )
                        THEN excluded.offer_snapshot
                    ELSE offer_scores.offer_snapshot
                END,
                criteria_fingerprint = CASE
                    WHEN excluded.status = 'excluded'
                        THEN excluded.criteria_fingerprint
                    ELSE offer_scores.criteria_fingerprint
                END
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
                fit.explanation_status.value,
                _encode_explanation_fields(fit.explanation_fields),
                status_blob,
                fit.scoring_reliability.value,
                fit.scoring_fingerprint,
                snapshot_job_offer(fit.offer),
            ),
        )

    def list_scored_records(self) -> tuple[OfferScoreRecord, ...]:
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT linkedin_id, status, score, dimension_scores, explanation,
                       strengths, unmet_requirements, criteria_fingerprint,
                       explanation_status, explanation_fields,
                       dimension_statuses, scoring_reliability, scoring_fingerprint,
                       offer_snapshot
                FROM offer_scores
                WHERE status IN (?, ?)
                """,
                (
                    OfferScoreStatus.SEEN.value,
                    OfferScoreStatus.DISCARDED.value,
                ),
            ).fetchall()
        return tuple(_row_to_record(str(row[0]), row[1:]) for row in rows)

    def offer_snapshot_for(self, linkedin_id: str) -> str:
        with self._connection() as conn:
            row = conn.execute(
                "SELECT offer_snapshot FROM offer_scores WHERE linkedin_id = ?",
                (linkedin_id,),
            ).fetchone()
        if row is None:
            return ""
        return str(row[0] or "")

    def clear_recovery_snapshot(self) -> None:
        with self._connection() as conn:
            conn.execute("DELETE FROM daily_selection_recovery WHERE id = 1")
            conn.commit()

    def _write_recovery(
        self,
        conn: sqlite3.Connection,
        recovery: RecoverySelectionSnapshot | RecoveryKeep,
    ) -> None:
        if isinstance(recovery, RecoveryKeep):
            return
        if not recovery.offers:
            conn.execute("DELETE FROM daily_selection_recovery WHERE id = 1")
            return
        updated_at = _iso_utc(datetime.now(timezone.utc))
        payload = json.dumps(recovery.model_dump(mode="json"), ensure_ascii=False)
        conn.execute(
            """
            INSERT INTO daily_selection_recovery (id, payload, updated_at)
            VALUES (1, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                payload = excluded.payload,
                updated_at = excluded.updated_at
            """,
            (payload, updated_at),
        )

    def _init_schema(self, conn: sqlite3.Connection) -> None:
        conn.executescript(_SCHEMA)
        _ensure_dimension_scores_column(conn)
        _ensure_criteria_fingerprint_column(conn)
        _ensure_explanation_status_column(conn)
        _ensure_explanation_fields_column(conn)
        _ensure_dimension_statuses_column(conn)
        _ensure_scoring_reliability_column(conn)
        _ensure_scoring_fingerprint_column(conn)
        _ensure_offer_snapshot_column(conn)
        _migrate_legacy_explanation_status(conn)
        _migrate_detail_failures_marked_as_excluded(conn)
        conn.commit()


def _migrate_detail_failures_marked_as_excluded(conn: sqlite3.Connection) -> None:
    """Fichas ilegibles mal guardadas como excluded bloqueaban la recogida."""
    conn.execute(
        """
        UPDATE offer_scores
        SET status = ?
        WHERE status = ?
          AND score = 0
          AND dimension_scores = '{}'
          AND explanation = ''
          AND strengths = '[]'
          AND unmet_requirements = '[]'
        """,
        (
            OfferScoreStatus.DETAIL_UNREADABLE.value,
            OfferScoreStatus.EXCLUDED.value,
        ),
    )


def _row_to_record(linkedin_id: str, row: tuple[object, ...]) -> OfferScoreRecord:
    (
        status_raw,
        score,
        dimension_raw,
        explanation,
        strengths_raw,
        unmet_raw,
        criteria_fingerprint,
        explanation_status_raw,
        explanation_fields_raw,
        dimension_statuses_raw,
        scoring_reliability_raw,
        scoring_fingerprint_raw,
        offer_snapshot_raw,
    ) = row
    del offer_snapshot_raw
    explanation_status = _normalize_explanation_status(
        status=str(status_raw),
        explanation=str(explanation),
        strengths_raw=str(strengths_raw),
        unmet_raw=str(unmet_raw),
        stored=ExplanationStatus(str(explanation_status_raw)),
    )
    return OfferScoreRecord(
        linkedin_id=linkedin_id,
        status=OfferScoreStatus(str(status_raw)),
        score=int(score),
        dimension_scores=_decode_dimension_scores(str(dimension_raw)),
        explanation=str(explanation),
        strengths=tuple(json.loads(str(strengths_raw))),
        unmet_requirements=tuple(json.loads(str(unmet_raw))),
        criteria_fingerprint=str(criteria_fingerprint or ""),
        explanation_status=explanation_status,
        explanation_fields=_align_explanation_fields(
            explanation_status=explanation_status,
            fields=_decode_explanation_fields(
                str(explanation_fields_raw),
                fallback_status=explanation_status,
            ),
            explanation=str(explanation),
            strengths_raw=str(strengths_raw),
            unmet_raw=str(unmet_raw),
        ),
        dimension_statuses=_decode_dimension_statuses(str(dimension_statuses_raw)),
        scoring_reliability=_decode_scoring_reliability(
            str(scoring_reliability_raw or "")
        ),
        scoring_fingerprint=str(scoring_fingerprint_raw or ""),
    )


def _align_explanation_fields(
    *,
    explanation_status: ExplanationStatus,
    fields: ExplanationFieldStatuses,
    explanation: str,
    strengths_raw: str,
    unmet_raw: str,
) -> ExplanationFieldStatuses:
    if explanation_status is not ExplanationStatus.NOT_EVALUATED:
        return fields
    uniform = ExplanationFieldStatuses.uniform(ExplanationStatus.EVALUATED)
    if fields != uniform:
        return fields
    strengths = json.loads(strengths_raw)
    unmet = json.loads(unmet_raw)
    if explanation.strip() or strengths or unmet:
        return fields
    return ExplanationFieldStatuses.uniform(ExplanationStatus.NOT_EVALUATED)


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


def _ensure_criteria_fingerprint_column(conn: sqlite3.Connection) -> None:
    columns = {row[1] for row in conn.execute("PRAGMA table_info(offer_scores)")}
    if "criteria_fingerprint" in columns:
        return
    conn.execute(
        """
        ALTER TABLE offer_scores
        ADD COLUMN criteria_fingerprint TEXT NOT NULL DEFAULT ''
        """
    )


def _ensure_explanation_status_column(conn: sqlite3.Connection) -> None:
    columns = {row[1] for row in conn.execute("PRAGMA table_info(offer_scores)")}
    if "explanation_status" in columns:
        return
    conn.execute(
        """
        ALTER TABLE offer_scores
        ADD COLUMN explanation_status TEXT NOT NULL DEFAULT 'not_evaluated'
        """
    )


def _ensure_explanation_fields_column(conn: sqlite3.Connection) -> None:
    columns = {row[1] for row in conn.execute("PRAGMA table_info(offer_scores)")}
    if "explanation_fields" in columns:
        return
    conn.execute(
        """
        ALTER TABLE offer_scores
        ADD COLUMN explanation_fields TEXT NOT NULL DEFAULT '{}'
        """
    )


def _migrate_legacy_explanation_status(conn: sqlite3.Connection) -> None:
    not_evaluated_fields = _encode_explanation_fields(
        ExplanationFieldStatuses.uniform(ExplanationStatus.NOT_EVALUATED)
    )
    conn.execute(
        """
        UPDATE offer_scores
        SET explanation_status = ?,
            explanation_fields = ?
        WHERE explanation_status = ?
          AND status IN (?, ?)
          AND explanation = ''
          AND strengths = '[]'
          AND unmet_requirements = '[]'
        """,
        (
            ExplanationStatus.NOT_EVALUATED.value,
            not_evaluated_fields,
            ExplanationStatus.EVALUATED.value,
            OfferScoreStatus.SEEN.value,
            OfferScoreStatus.DISCARDED.value,
        ),
    )


def _normalize_explanation_status(
    *,
    status: str,
    explanation: str,
    strengths_raw: str,
    unmet_raw: str,
    stored: ExplanationStatus,
) -> ExplanationStatus:
    if stored is not ExplanationStatus.EVALUATED:
        return stored
    if status not in _SCORED_STATUSES:
        return stored
    strengths = json.loads(strengths_raw)
    unmet = json.loads(unmet_raw)
    if explanation.strip() or strengths or unmet:
        return stored
    return ExplanationStatus.NOT_EVALUATED


def _encode_explanation_fields(fields: ExplanationFieldStatuses) -> str:
    return json.dumps(fields.model_dump(), ensure_ascii=False)


def _decode_explanation_fields(
    raw: str,
    *,
    fallback_status: ExplanationStatus,
) -> ExplanationFieldStatuses:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        data = {}
    if not isinstance(data, dict) or not data:
        return ExplanationFieldStatuses.uniform(fallback_status)
    try:
        return ExplanationFieldStatuses.model_validate(data)
    except ValueError:
        return ExplanationFieldStatuses.uniform(fallback_status)


def _ensure_dimension_statuses_column(conn: sqlite3.Connection) -> None:
    columns = {row[1] for row in conn.execute("PRAGMA table_info(offer_scores)")}
    if "dimension_statuses" in columns:
        return
    conn.execute(
        """
        ALTER TABLE offer_scores
        ADD COLUMN dimension_statuses TEXT NOT NULL DEFAULT '{}'
        """
    )


def _ensure_scoring_reliability_column(conn: sqlite3.Connection) -> None:
    columns = {row[1] for row in conn.execute("PRAGMA table_info(offer_scores)")}
    if "scoring_reliability" in columns:
        return
    conn.execute(
        """
        ALTER TABLE offer_scores
        ADD COLUMN scoring_reliability TEXT NOT NULL DEFAULT 'legacy'
        """
    )


def _ensure_scoring_fingerprint_column(conn: sqlite3.Connection) -> None:
    columns = {row[1] for row in conn.execute("PRAGMA table_info(offer_scores)")}
    if "scoring_fingerprint" in columns:
        return
    conn.execute(
        """
        ALTER TABLE offer_scores
        ADD COLUMN scoring_fingerprint TEXT NOT NULL DEFAULT ''
        """
    )


def _ensure_offer_snapshot_column(conn: sqlite3.Connection) -> None:
    columns = {row[1] for row in conn.execute("PRAGMA table_info(offer_scores)")}
    if "offer_snapshot" in columns:
        return
    conn.execute(
        """
        ALTER TABLE offer_scores
        ADD COLUMN offer_snapshot TEXT NOT NULL DEFAULT ''
        """
    )


def _decode_scoring_reliability(raw: str) -> ScoringReliability:
    if not raw.strip():
        return ScoringReliability.LEGACY
    try:
        return ScoringReliability(raw.strip())
    except ValueError:
        return ScoringReliability.LEGACY


def _decode_dimension_statuses(raw: str) -> OfferDimensionStatuses:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        data = {}
    if not isinstance(data, dict) or not data:
        return OfferDimensionStatuses.uniform(DimensionValueStatus.LEGACY)
    try:
        return OfferDimensionStatuses.model_validate(data)
    except ValueError:
        return OfferDimensionStatuses.uniform(DimensionValueStatus.LEGACY)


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
