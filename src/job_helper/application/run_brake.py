"""Freno de ejecuciones ante señales de riesgo y registro de su resultado."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit

from job_helper.application.run_blocker import RunBlocker
from job_helper.application.run_log_writer import PageVisit, RunLogEntry, RunLogWriter
from job_helper.domain.criteria import ExecutionLimits
from job_helper.domain.risk_signal import RiskSignal, detect_risk


class RunBlockedError(Exception):
    """La ejecución no puede empezar mientras persista el bloqueo."""


class RiskDetectedError(Exception):
    """Una señal de riesgo frenó la ejecución y activó el bloqueo."""

    def __init__(self, signal: RiskSignal) -> None:
        self.signal = signal
        super().__init__(
            f"Ejecución frenada por la señal {signal.value}; requiere revisión manual."
        )


class RunPersistenceError(Exception):
    """No se pudo persistir el bloqueo o el registro de la ejecución."""


_RUN_BLOCKED_MESSAGE = (
    "La ejecución está bloqueada; borra manualmente el bloqueo para poder reanudarla."
)


def ensure_run_not_blocked(blocker: RunBlocker) -> None:
    """Comprueba el bloqueo antes de arrancar Chrome u otra preparación costosa."""
    if blocker.blocked():
        raise RunBlockedError(_RUN_BLOCKED_MESSAGE)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RunBrake:
    """Controla una única ejecución y garantiza su registro al terminar."""

    def __init__(
        self,
        blocker: RunBlocker,
        log_writer: RunLogWriter,
        *,
        clock: Callable[[], datetime] = utc_now,
        run_id: str | None = None,
    ) -> None:
        self._blocker = blocker
        self._log_writer = log_writer
        self._clock = clock
        self._run_id = run_id
        self._started = False
        self._ended = False
        self._started_at: datetime | None = None
        self._pages: list[PageVisit] = []
        self._max_searches = 0
        self._max_offers_opened = 0
        self._max_profiles_visited = 0

    def start(self, *, limits: ExecutionLimits) -> None:
        """Empieza la ejecución salvo que exista un bloqueo persistente."""
        if self._started:
            raise RuntimeError("Un RunBrake solo admite una ejecución.")
        if self._blocker.blocked():
            raise RunBlockedError(_RUN_BLOCKED_MESSAGE)

        self._started_at = self._clock()
        self._max_searches = limits.max_searches
        self._max_offers_opened = limits.max_offers_opened
        self._max_profiles_visited = limits.max_profiles_visited
        self._started = True

    def observe(self, *, url: str, title: str) -> None:
        """Registra una página y frena la ejecución si presenta riesgo."""
        self._require_active_run()
        visited_at = self._clock()
        split_url = urlsplit(url)
        sanitized_url = urlunsplit(
            (split_url.scheme, split_url.netloc, split_url.path, "", "")
        )
        self._pages.append(PageVisit(url=sanitized_url, visited_at=visited_at))

        signal = detect_risk(url=url, title=title)
        if signal is None:
            return

        self._ended = True
        try:
            self._blocker.block(signal=signal.value, when=visited_at)
        except OSError as cause:
            raise RunPersistenceError(
                "No se pudo guardar el bloqueo de la ejecución."
            ) from cause
        self._write_run_log(
            finished_at=self._clock(),
            signal=signal,
            result="stopped_by_risk",
        )
        raise RiskDetectedError(signal)

    def finish(self, *, result: str) -> None:
        """Termina la ejecución sin señal y escribe su único registro."""
        self._require_active_run()
        finished_at = self._clock()
        self._ended = True
        self._write_run_log(finished_at=finished_at, signal=None, result=result)

    def record_preparation_failure(
        self,
        *,
        limits: ExecutionLimits | None = None,
    ) -> None:
        """Registra ``failed`` si la preparación falla antes de ``start``."""
        if self._started or self._ended:
            return
        started_at = self._clock()
        finished_at = self._clock()
        max_searches = limits.max_searches if limits is not None else 0
        max_offers = limits.max_offers_opened if limits is not None else 0
        max_profiles = limits.max_profiles_visited if limits is not None else 0
        try:
            self._log_writer.write(
                RunLogEntry(
                    started_at=started_at,
                    finished_at=finished_at,
                    pages=(),
                    max_searches=max_searches,
                    max_offers_opened=max_offers,
                    max_profiles_visited=max_profiles,
                    signal=None,
                    result="failed",
                    run_id=self._run_id,
                )
            )
        except OSError as cause:
            raise RunPersistenceError(
                "No se pudo escribir el registro de la ejecución."
            ) from cause
        self._ended = True

    def require_active(self) -> None:
        """Comprueba que hay una ejecución activa antes de navegar."""
        self._require_active_run()

    def is_run_active(self) -> bool:
        """Indica si la ejecución empezó y aún no ha terminado."""
        return self._started and not self._ended

    def _require_active_run(self) -> None:
        if not self._started or self._ended:
            raise RuntimeError("No hay una ejecución activa.")

    def _write_run_log(
        self,
        *,
        finished_at: datetime,
        signal: RiskSignal | None,
        result: str,
    ) -> None:
        assert self._started_at is not None
        try:
            self._log_writer.write(
                RunLogEntry(
                    started_at=self._started_at,
                    finished_at=finished_at,
                    pages=tuple(self._pages),
                    max_searches=self._max_searches,
                    max_offers_opened=self._max_offers_opened,
                    max_profiles_visited=self._max_profiles_visited,
                    signal=signal,
                    result=result,
                    run_id=self._run_id,
                )
            )
        except OSError as cause:
            raise RunPersistenceError(
                "No se pudo escribir el registro de la ejecución."
            ) from cause


def build_run_brake(
    blocker: RunBlocker,
    log_writer: RunLogWriter,
    *,
    clock: Callable[[], datetime] = utc_now,
    run_id: str | None = None,
) -> RunBrake:
    return RunBrake(blocker, log_writer, clock=clock, run_id=run_id)
