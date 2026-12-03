"""Integración del freno con los adaptadores reales de ficheros."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from job_helper.application.run_brake import RiskDetectedError, build_run_brake
from job_helper.domain.criteria import ExecutionLimits
from job_helper.domain.risk_signal import RiskSignal
from job_helper.infrastructure.storage.run_block import FileRunBlocker
from job_helper.infrastructure.storage.run_log import JsonRunLog

_STARTED_AT = datetime(2026, 12, 2, 9, 0, tzinfo=timezone.utc)
_FIRST_VISIT_AT = datetime(2026, 12, 2, 9, 1, tzinfo=timezone.utc)
_RISK_VISIT_AT = datetime(2026, 12, 2, 9, 2, tzinfo=timezone.utc)
_FINISHED_AT = datetime(2026, 12, 2, 9, 3, tzinfo=timezone.utc)


def test_ejecucion_frenada_deja_bloqueo_y_log_reales(tmp_path: Path) -> None:
    data_path = tmp_path / "data"
    block_path = data_path / "run-block"
    log_path = data_path / "runs.jsonl"
    moments = iter([_STARTED_AT, _FIRST_VISIT_AT, _RISK_VISIT_AT, _FINISHED_AT])
    brake = build_run_brake(
        FileRunBlocker(block_path),
        JsonRunLog(log_path),
        clock=lambda: next(moments),
    )
    brake.start(
        limits=ExecutionLimits(
            max_searches=2,
            max_offers_opened=7,
            max_profiles_visited=4,
            fit_threshold=85,
        )
    )
    brake.observe(url="https://www.linkedin.com/jobs/search/", title="")

    with pytest.raises(RiskDetectedError) as exc_info:
        brake.observe(
            url=(
                "https://www.linkedin.com/checkpoint/challenge"
                "?keywords=python&location=Madrid#results"
            ),
            title="LinkedIn",
        )

    assert exc_info.value.signal is RiskSignal.CAPTCHA
    assert json.loads(block_path.read_text(encoding="utf-8")) == {
        "signal": "captcha",
        "blocked_at": "2026-12-02T09:02:00+00:00",
    }
    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    payload = json.loads(lines[0])
    expected = {
        "started_at": "2026-12-02T09:00:00+00:00",
        "finished_at": "2026-12-02T09:03:00+00:00",
        "pages": [
            {
                "url": "https://www.linkedin.com/jobs/search/",
                "visited_at": "2026-12-02T09:01:00+00:00",
            },
            {
                "url": "https://www.linkedin.com/checkpoint/challenge",
                "visited_at": "2026-12-02T09:02:00+00:00",
            },
        ],
        "max_searches": 2,
        "max_offers_opened": 7,
        "max_profiles_visited": 4,
        "signal": "captcha",
        "result": "stopped_by_risk",
    }
    assert list(payload) == list(expected)
    assert payload == expected
