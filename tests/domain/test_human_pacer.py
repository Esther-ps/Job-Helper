"""Tests del cálculo de pausas humanas."""

from __future__ import annotations

import ast
import random
from pathlib import Path

import pytest

import job_helper.domain.human_pacer as human_pacer
from job_helper.domain.human_pacer import (
    between_steps_delay,
    max_offer_open_seconds,
    offer_detail_retry_wait_ms,
    offer_detail_wait_budget_ms,
    offer_reading_delay,
    offer_step_delay,
    reading_delay,
    startup_delay,
)

_SHORT_SEED = 0
_LONG_SEED = 14
_MODULE_PATH = Path(human_pacer.__file__)


def test_startup_delay_range() -> None:
    random.seed(1)
    samples = [startup_delay() for _ in range(20)]
    assert all(3.0 <= value <= 12.0 for value in samples)
    assert len(set(samples)) >= 2


def test_between_steps_short_branch() -> None:
    random.seed(_SHORT_SEED)
    value = between_steps_delay()
    assert 0.8 <= value <= 3.0


def test_between_steps_long_branch() -> None:
    random.seed(_LONG_SEED)
    value = between_steps_delay()
    assert 8.0 <= value <= 25.0


def test_reading_delay_scales_with_length() -> None:
    random.seed(0)
    short = reading_delay("x" * 10)
    random.seed(0)
    long = reading_delay("x" * 100)
    assert short >= 0.5
    assert long >= 0.5
    assert long > short


def test_reading_delay_empty_text() -> None:
    random.seed(0)
    value = reading_delay("")
    assert 0.5 <= value <= 1.8


@pytest.mark.parametrize("seed", [0, 1, 42])
def test_reading_delay_is_capped_for_long_text(seed: int) -> None:
    random.seed(seed)
    value = reading_delay("x" * 100_000)
    assert value <= 30.0


def test_offer_step_delay_is_short() -> None:
    random.seed(0)
    values = [offer_step_delay() for _ in range(30)]
    assert all(0.4 <= value <= 1.2 for value in values)


def test_offer_reading_delay_capped() -> None:
    random.seed(1)
    assert offer_reading_delay("x" * 50_000) <= 4.0


def test_offer_detail_wait_budget_fits_total_open_budget() -> None:
    random.seed(0)
    rough = (
        offer_step_delay() * 4
        + offer_detail_wait_budget_ms() / 1000.0
        + offer_detail_retry_wait_ms() / 1000.0
        + offer_reading_delay("x" * 2000)
    )
    assert rough <= max_offer_open_seconds() + 1.0


def test_domain_pacer_does_not_sleep() -> None:
    source = _MODULE_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source)
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name.split(".", maxsplit=1)[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module.split(".", maxsplit=1)[0])
    assert "time" not in imports
    assert "sleep" not in source
