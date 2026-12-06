"""Cálculo de pausas humanas. No duerme."""

from __future__ import annotations

import random

_LONG_STEP_PROBABILITY = 0.12
_MAX_READING_DELAY = 30.0
_SEARCH_BROWSE_STEP_SECONDS = 30.0
_SEARCH_BROWSE_STEP_JITTER = 3.0
_SEARCH_BROWSE_MIN_STEPS = 2


def startup_delay() -> float:
    return random.uniform(3.0, 12.0)


def search_browse_step_delay() -> float:
    """Pausa entre scrolls durante la exploración del listado (≈30 s)."""
    return random.uniform(
        _SEARCH_BROWSE_STEP_SECONDS - _SEARCH_BROWSE_STEP_JITTER,
        _SEARCH_BROWSE_STEP_SECONDS + _SEARCH_BROWSE_STEP_JITTER,
    )


def search_browse_min_steps() -> int:
    """Pasos mínimos de scroll (2 × ~30 s ≈ 1 minuto en listado)."""
    return _SEARCH_BROWSE_MIN_STEPS


def typing_char_delay() -> float:
    """Retardo entre teclas al escribir en el buscador."""
    return random.uniform(0.05, 0.14)


def between_steps_delay() -> float:
    if random.random() < _LONG_STEP_PROBABILITY:
        return random.uniform(8.0, 25.0)
    return random.uniform(0.8, 3.0)


def reading_delay(text: str) -> float:
    jitter = random.uniform(-0.3, 0.8)
    return min(_MAX_READING_DELAY, max(0.5, 1.0 + 0.04 * len(text) + jitter))
