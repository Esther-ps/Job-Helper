"""Lectura del último registro de ejecución."""

from __future__ import annotations

from pathlib import Path

from job_helper.application.notebook_run_log import read_last_run_result


def test_read_last_run_result_returns_last_line(tmp_path: Path) -> None:
    log = tmp_path / "runs.jsonl"
    log.write_text(
        '{"result": "failed"}\n{"result": "completed"}\n',
        encoding="utf-8",
    )
    assert read_last_run_result(log) == "completed"


def test_read_last_run_result_missing_file() -> None:
    assert read_last_run_result(Path("no-existe.jsonl")) is None
