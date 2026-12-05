"""Ejecución de Chrome/Playwright compatible con el kernel de Jupyter."""

from __future__ import annotations

import concurrent.futures
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


def run_notebook_worker_task(fn: Callable[[], T]) -> T:
    """Ejecuta ``fn`` en un hilo dedicado.

    El API síncrono de Playwright no debe correr en el hilo principal de
    IPython cuando hay un bucle asyncio activo.
    """
    with concurrent.futures.ThreadPoolExecutor(
        max_workers=1,
        thread_name_prefix="job-helper-notebook",
    ) as pool:
        return pool.submit(fn).result()
