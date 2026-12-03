"""Tests del adaptador de espera real."""

from __future__ import annotations

from job_helper.infrastructure.browser import sleep as sleep_module


def test_sleep_delegates_to_time_sleep(monkeypatch) -> None:
    calls: list[float] = []

    def fake_sleep(seconds: float) -> None:
        calls.append(seconds)

    monkeypatch.setattr(sleep_module.time, "sleep", fake_sleep)
    sleep_module.sleep(1.5)
    assert calls == [1.5]
