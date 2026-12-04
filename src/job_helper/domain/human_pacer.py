"""Cálculo de pausas humanas. No duerme."""

from __future__ import annotations

import random

_LONG_STEP_PROBABILITY = 0.12
_MAX_READING_DELAY = 30.0


def startup_delay() -> float:
    return random.uniform(3.0, 12.0)


def between_steps_delay() -> float:
    if random.random() < _LONG_STEP_PROBABILITY:
        return random.uniform(8.0, 25.0)
    return random.uniform(0.8, 3.0)


def reading_delay(text: str) -> float:
    jitter = random.uniform(-0.3, 0.8)
    return min(_MAX_READING_DELAY, max(0.5, 1.0 + 0.04 * len(text) + jitter))
