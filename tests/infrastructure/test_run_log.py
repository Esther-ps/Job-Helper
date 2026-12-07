"""Pruebas del registro JSONL con ficheros reales."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from job_helper.application.run_log_writer import (
    PageVisit,
    RunLogEntry,
    RunLogWriter,
)
from job_helper.domain.risk_signal import RiskSignal
from job_helper.infrastructure.storage.run_log import JsonRunLog

_STARTED_AT = datetime(
    2026,
    12,
    2,
    10,
    0,
    tzinfo=timezone(timedelta(hours=1)),
)
_VISITED_AT = datetime(2026, 12, 2, 9, 1, tzinfo=timezone.utc)
_FINISHED_AT = datetime(2026, 12, 2, 9, 2, tzinfo=timezone.utc)


def _entry(
    *,
    result: str = "stopped_by_risk",
    signal: RiskSignal | None = RiskSignal.CAPTCHA,
) -> RunLogEntry:
    return RunLogEntry(
        started_at=_STARTED_AT,
        finished_at=_FINISHED_AT,
        pages=(
            PageVisit(
                url="https://www.linkedin.com/jobs/view/123",
                visited_at=_VISITED_AT,
            ),
        ),
        max_searches=2,
        max_offers_opened=7,
        max_profiles_visited=3,
        signal=signal,
        result=result,
    )


def test_write_solo_escribe_las_claves_del_contrato(tmp_path: Path) -> None:
    path = tmp_path / "data" / "runs.jsonl"
    writer = JsonRunLog(path)

    writer.write(_entry())

    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    payload = json.loads(lines[0])
    expected = {
        "started_at": "2026-12-02T09:00:00+00:00",
        "finished_at": "2026-12-02T09:02:00+00:00",
        "pages": [
            {
                "url": "https://www.linkedin.com/jobs/view/123",
                "visited_at": "2026-12-02T09:01:00+00:00",
            }
        ],
        "max_searches": 2,
        "max_offers_opened": 7,
        "max_profiles_visited": 3,
        "signal": "captcha",
        "result": "stopped_by_risk",
    }
    assert isinstance(writer, RunLogWriter)
    assert list(payload) == list(expected)
    assert payload == expected
    assert list(payload["pages"][0]) == ["url", "visited_at"]


def test_write_includes_run_id_when_provided(tmp_path: Path) -> None:
    path = tmp_path / "data" / "runs.jsonl"
    writer = JsonRunLog(path)

    writer.write(
        RunLogEntry(
            started_at=_STARTED_AT,
            finished_at=_FINISHED_AT,
            pages=(),
            max_searches=0,
            max_offers_opened=0,
            max_profiles_visited=0,
            signal=None,
            result="completed_empty",
            run_id="notebook-run-1",
        )
    )

    payload = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
    assert payload["run_id"] == "notebook-run-1"


def test_write_anade_una_linea_por_ejecucion(tmp_path: Path) -> None:
    path = tmp_path / "data" / "runs.jsonl"
    writer = JsonRunLog(path)

    writer.write(_entry())
    writer.write(_entry(result="completed", signal=None))

    entries = [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
    ]
    assert len(entries) == 2
    assert entries[0]["result"] == "stopped_by_risk"
    assert entries[0]["signal"] == "captcha"
    assert entries[1]["result"] == "completed"
    assert entries[1]["signal"] is None


def test_write_propaga_file_exists_error(tmp_path: Path) -> None:
    parent = tmp_path / "data"
    parent.write_text("no es un directorio", encoding="utf-8")
    writer = JsonRunLog(parent / "runs.jsonl")

    with pytest.raises(FileExistsError):
        writer.write(_entry())

    assert parent.read_text(encoding="utf-8") == "no es un directorio"
