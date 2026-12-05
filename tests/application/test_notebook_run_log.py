"""Lectura del último registro de ejecución."""

from __future__ import annotations

from pathlib import Path

from job_helper.application.notebook_run_log import (
    count_run_log_entries,
    read_last_run_result,
    read_run_result_after,
)


def test_read_last_run_result_returns_last_line(tmp_path: Path) -> None:
    log = tmp_path / "runs.jsonl"
    log.write_text(
        '{"result": "failed"}\n{"result": "completed"}\n',
        encoding="utf-8",
    )
    assert read_last_run_result(log) == "completed"


def test_read_last_run_result_missing_file() -> None:
    assert read_last_run_result(Path("no-existe.jsonl")) is None


def test_read_run_result_after_ignores_previous_entries(tmp_path: Path) -> None:
    log = tmp_path / "runs.jsonl"
    log.write_text('{"result": "failed"}\n', encoding="utf-8")
    before = count_run_log_entries(log)
    assert read_run_result_after(log, before) is None


def test_read_run_result_after_reads_new_line_only(tmp_path: Path) -> None:
    log = tmp_path / "runs.jsonl"
    log.write_text('{"result": "failed"}\n', encoding="utf-8")
    before = count_run_log_entries(log)
    with log.open("a", encoding="utf-8") as stream:
        stream.write('{"result": "completed_empty"}\n')
    assert read_run_result_after(log, before) == "completed_empty"


def test_read_run_result_after_rejects_multiple_new_lines(tmp_path: Path) -> None:
    log = tmp_path / "runs.jsonl"
    log.write_text('{"result": "failed"}\n', encoding="utf-8")
    before = count_run_log_entries(log)
    with log.open("a", encoding="utf-8") as stream:
        stream.write('{"result": "completed"}\n{"result": "completed_empty"}\n')
    assert read_run_result_after(log, before) is None
