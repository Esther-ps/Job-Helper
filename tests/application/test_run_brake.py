"""Pruebas de RunBrake con puertos dobles y reloj falso."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from job_helper.application.run_brake import (
    RiskDetectedError,
    RunBlockedError,
    RunBrake,
    RunPersistenceError,
    build_run_brake,
    ensure_run_not_blocked,
)
from job_helper.application.run_log_writer import PageVisit, RunLogEntry
from job_helper.domain.criteria import ExecutionLimits
from job_helper.domain.risk_signal import RiskSignal

_STARTED_AT = datetime(2026, 12, 2, 9, 0, tzinfo=timezone.utc)
_VISITED_AT = datetime(2026, 12, 2, 9, 1, tzinfo=timezone.utc)
_SECOND_VISIT_AT = datetime(2026, 12, 2, 9, 2, tzinfo=timezone.utc)
_FINISHED_AT = datetime(2026, 12, 2, 9, 3, tzinfo=timezone.utc)


class FakeClock:
    def __init__(self, *moments: datetime) -> None:
        self._moments = iter(moments)
        self.calls = 0

    def __call__(self) -> datetime:
        self.calls += 1
        return next(self._moments)


class FakeRunBlocker:
    def __init__(self, *, blocked: bool = False) -> None:
        self.is_blocked = blocked
        self.blocked_calls = 0
        self.block_calls: list[tuple[str, datetime]] = []

    def blocked(self) -> bool:
        self.blocked_calls += 1
        return self.is_blocked

    def block(self, *, signal: str, when: datetime) -> None:
        self.block_calls.append((signal, when))
        self.is_blocked = True


class FakeRunLogWriter:
    def __init__(self) -> None:
        self.entries: list[RunLogEntry] = []

    def write(self, entry: RunLogEntry) -> None:
        self.entries.append(entry)


def _limits() -> ExecutionLimits:
    return ExecutionLimits(
        max_searches=2,
        max_offers_opened=7,
        max_profiles_visited=3,
        fit_threshold=85,
    )


def _build_brake(
    *moments: datetime,
    blocked: bool = False,
) -> tuple[RunBrake, FakeRunBlocker, FakeRunLogWriter, FakeClock]:
    blocker = FakeRunBlocker(blocked=blocked)
    writer = FakeRunLogWriter()
    clock = FakeClock(*moments)
    brake = build_run_brake(blocker, writer, clock=clock)
    return brake, blocker, writer, clock


def test_observe_frena_escribe_el_bloqueo_y_deja_log() -> None:
    brake, blocker, writer, clock = _build_brake(
        _STARTED_AT,
        _VISITED_AT,
        _FINISHED_AT,
    )
    brake.start(limits=_limits())
    url = "https://www.linkedin.com/checkpoint/challenge"

    with pytest.raises(RiskDetectedError) as exc_info:
        brake.observe(url=url, title="LinkedIn")

    assert exc_info.value.signal is RiskSignal.CAPTCHA
    assert RiskSignal.CAPTCHA.value in str(exc_info.value)
    assert url not in str(exc_info.value)
    assert blocker.block_calls == [(RiskSignal.CAPTCHA.value, _VISITED_AT)]
    assert writer.entries == [
        RunLogEntry(
            started_at=_STARTED_AT,
            finished_at=_FINISHED_AT,
            pages=(PageVisit(url=url, visited_at=_VISITED_AT),),
            max_searches=2,
            max_offers_opened=7,
            max_profiles_visited=3,
            signal=RiskSignal.CAPTCHA,
            result="stopped_by_risk",
        )
    ]
    assert clock.calls == 3


def test_ensure_run_not_blocked_matches_start_guard() -> None:
    blocker = FakeRunBlocker(blocked=True)
    with pytest.raises(RunBlockedError):
        ensure_run_not_blocked(blocker)


def test_record_preparation_failure_writes_failed_log() -> None:
    writer = FakeRunLogWriter()
    brake = build_run_brake(FakeRunBlocker(), writer, clock=lambda: _STARTED_AT)
    brake.record_preparation_failure(limits=_limits())
    assert len(writer.entries) == 1
    assert writer.entries[0].result == "failed"
    assert writer.entries[0].max_searches == _limits().max_searches


def test_start_rechaza_la_ejecucion_con_bloqueo_presente() -> None:
    brake, blocker, writer, clock = _build_brake(blocked=True)

    with pytest.raises(RunBlockedError) as exc_info:
        brake.start(limits=_limits())

    assert "manual" in str(exc_info.value).casefold()
    assert blocker.is_blocked
    assert blocker.blocked_calls == 1
    assert blocker.block_calls == []
    assert writer.entries == []
    assert clock.calls == 0


def test_start_acepta_la_ejecucion_tras_el_borrado_manual() -> None:
    brake, blocker, writer, clock = _build_brake(
        _STARTED_AT,
        _VISITED_AT,
        _FINISHED_AT,
        blocked=True,
    )
    with pytest.raises(RunBlockedError):
        brake.start(limits=_limits())

    blocker.is_blocked = False
    next_brake = build_run_brake(blocker, writer, clock=clock)
    next_brake.start(limits=_limits())
    next_brake.observe(
        url="https://www.linkedin.com/jobs/search/",
        title="Empleos de Python",
    )
    next_brake.finish(result="completed")

    assert blocker.blocked_calls == 2
    assert blocker.block_calls == []
    assert len(writer.entries) == 1
    assert writer.entries[0].result == "completed"
    assert writer.entries[0].signal is None


def test_finish_deja_log_con_paginas_tiempos_limites_y_resultado() -> None:
    brake, blocker, writer, _ = _build_brake(
        _STARTED_AT,
        _VISITED_AT,
        _SECOND_VISIT_AT,
        _FINISHED_AT,
    )
    first_url = "https://www.linkedin.com/jobs/search/"
    second_url = "https://www.linkedin.com/jobs/view/123"
    brake.start(limits=_limits())
    brake.observe(url=first_url, title="")
    brake.observe(url=second_url, title="Desarrollador Python")

    brake.finish(result="completed")

    assert blocker.block_calls == []
    assert writer.entries == [
        RunLogEntry(
            started_at=_STARTED_AT,
            finished_at=_FINISHED_AT,
            pages=(
                PageVisit(url=first_url, visited_at=_VISITED_AT),
                PageVisit(url=second_url, visited_at=_SECOND_VISIT_AT),
            ),
            max_searches=2,
            max_offers_opened=7,
            max_profiles_visited=3,
            signal=None,
            result="completed",
        )
    ]
    assert not hasattr(writer.entries[0], "fit_threshold")


def test_observe_registra_la_url_sin_query_ni_fragmento() -> None:
    brake, _, writer, _ = _build_brake(_STARTED_AT, _VISITED_AT, _FINISHED_AT)
    brake.start(limits=_limits())

    brake.observe(
        url=(
            "https://www.linkedin.com/jobs/search/"
            "?keywords=python&location=Madrid#results"
        ),
        title="Empleos de Python",
    )
    brake.finish(result="completed")

    assert writer.entries[0].pages == (
        PageVisit(
            url="https://www.linkedin.com/jobs/search/",
            visited_at=_VISITED_AT,
        ),
    )


def test_observe_y_finish_sin_start_fallan_sin_escribir() -> None:
    brake, blocker, writer, clock = _build_brake()

    with pytest.raises(RuntimeError):
        brake.observe(url="https://www.linkedin.com/jobs/search/", title="")
    with pytest.raises(RuntimeError):
        brake.finish(result="completed")

    assert blocker.blocked_calls == 0
    assert blocker.block_calls == []
    assert writer.entries == []
    assert clock.calls == 0


def test_run_brake_no_se_reutiliza_tras_finish() -> None:
    brake, blocker, writer, clock = _build_brake(_STARTED_AT, _FINISHED_AT)
    brake.start(limits=_limits())
    brake.finish(result="completed")

    with pytest.raises(RuntimeError):
        brake.observe(url="https://www.linkedin.com/jobs/search/", title="")
    with pytest.raises(RuntimeError):
        brake.finish(result="other")
    with pytest.raises(RuntimeError):
        brake.start(limits=_limits())

    assert len(writer.entries) == 1
    assert blocker.blocked_calls == 1
    assert blocker.block_calls == []
    assert clock.calls == 2


class FailingRunBlocker(FakeRunBlocker):
    def block(self, *, signal: str, when: datetime) -> None:
        raise OSError("disco lleno")


class FailingRunLogWriter(FakeRunLogWriter):
    def write(self, entry: RunLogEntry) -> None:
        raise OSError("sin permiso")


def test_observe_propaga_error_si_falla_el_bloqueo() -> None:
    blocker = FailingRunBlocker()
    writer = FakeRunLogWriter()
    clock = FakeClock(_STARTED_AT, _VISITED_AT)
    brake = build_run_brake(blocker, writer, clock=clock)
    brake.start(limits=_limits())

    with pytest.raises(RunPersistenceError) as exc_info:
        brake.observe(
            url="https://www.linkedin.com/checkpoint/challenge",
            title="LinkedIn",
        )

    assert "bloqueo" in str(exc_info.value).casefold()
    assert writer.entries == []
    with pytest.raises(RuntimeError):
        brake.finish(result="completed")


def test_observe_propaga_error_si_falla_el_log() -> None:
    blocker = FakeRunBlocker()
    writer = FailingRunLogWriter()
    clock = FakeClock(_STARTED_AT, _VISITED_AT, _FINISHED_AT)
    brake = build_run_brake(blocker, writer, clock=clock)
    brake.start(limits=_limits())

    with pytest.raises(RunPersistenceError) as exc_info:
        brake.observe(
            url="https://www.linkedin.com/checkpoint/challenge",
            title="LinkedIn",
        )

    assert "registro" in str(exc_info.value).casefold()
    assert len(blocker.block_calls) == 1
    assert isinstance(exc_info.value.__cause__, OSError)


def test_finish_propaga_error_si_falla_el_log() -> None:
    blocker = FakeRunBlocker()
    writer = FailingRunLogWriter()
    clock = FakeClock(_STARTED_AT, _FINISHED_AT)
    brake = build_run_brake(blocker, writer, clock=clock)
    brake.start(limits=_limits())

    with pytest.raises(RunPersistenceError):
        brake.finish(result="completed")

    assert blocker.block_calls == []


def test_run_brake_no_se_reutiliza_tras_frenar() -> None:
    brake, blocker, writer, clock = _build_brake(
        _STARTED_AT,
        _VISITED_AT,
        _FINISHED_AT,
    )
    brake.start(limits=_limits())
    with pytest.raises(RiskDetectedError):
        brake.observe(
            url="https://www.linkedin.com/authwall",
            title="LinkedIn",
        )

    with pytest.raises(RuntimeError):
        brake.observe(url="https://www.linkedin.com/jobs/search/", title="")
    with pytest.raises(RuntimeError):
        brake.finish(result="completed")
    with pytest.raises(RuntimeError):
        brake.start(limits=_limits())

    assert len(writer.entries) == 1
    assert len(blocker.block_calls) == 1
    assert blocker.blocked_calls == 1
    assert clock.calls == 3
