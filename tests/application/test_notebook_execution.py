"""Ejecución en hilo separado para Jupyter."""

from __future__ import annotations

import threading

from job_helper.application.notebook_execution import run_notebook_worker_task


def test_run_notebook_worker_task_runs_off_calling_thread() -> None:
    caller = threading.current_thread().ident
    worker: list[int] = []

    def record() -> int:
        worker.append(threading.current_thread().ident or 0)
        return 42

    result = run_notebook_worker_task(record)
    assert result == 42
    assert worker
    assert worker[0] != caller
