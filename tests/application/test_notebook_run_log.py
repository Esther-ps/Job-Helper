"""Lectura del registro por identificador de ejecución."""

from __future__ import annotations

from pathlib import Path

from job_helper.application.notebook_run_log import (
    new_notebook_execution_id,
    read_last_run_result,
    read_run_result_for_id,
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


def test_read_run_result_for_id_returns_matching_execution(tmp_path: Path) -> None:
    log = tmp_path / "runs.jsonl"
    mine = new_notebook_execution_id()
    other = new_notebook_execution_id()
    log.write_text(
        f'{{"result": "failed", "run_id": "{other}"}}\n'
        f'{{"result": "completed_empty", "run_id": "{mine}"}}\n'
        f'{{"result": "completed", "run_id": "{other}"}}\n',
        encoding="utf-8",
    )
    assert read_run_result_for_id(log, mine) == "completed_empty"


def test_read_run_result_for_id_ignores_lines_without_id(tmp_path: Path) -> None:
    log = tmp_path / "runs.jsonl"
    mine = new_notebook_execution_id()
    log.write_text(
        f'{{"result": "completed"}}\n{{"result": "failed", "run_id": "{mine}"}}\n',
        encoding="utf-8",
    )
    assert read_run_result_for_id(log, mine) == "failed"


def test_read_run_result_for_id_missing_when_log_never_written(tmp_path: Path) -> None:
    log = tmp_path / "runs.jsonl"
    assert read_run_result_for_id(log, new_notebook_execution_id()) is None


def test_concurrent_executions_do_not_steal_state_by_counting_lines(
    tmp_path: Path,
) -> None:
    """Regresión: otra ejecución no debe cambiar el estado leído para este run_id."""
    log = tmp_path / "runs.jsonl"
    execution_id = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    log.write_text(
        '{"result": "completed", "run_id": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"}\n'
        '{"result": "completed_partial",'
        ' "run_id": "cccccccccccccccccccccccccccccccc"}\n',
        encoding="utf-8",
    )
    assert read_run_result_for_id(log, execution_id) is None
