"""Mensajes y métricas de diagnóstico de la selección diaria."""

from __future__ import annotations

from job_helper.application.selection_diagnostics import (
    CollectionDiagnostics,
    ScoringDiagnostics,
    SelectionDiagnostics,
    resolve_empty_message,
)


def test_resolve_empty_message_when_scored_below_threshold() -> None:
    diagnostics = SelectionDiagnostics(
        collection=CollectionDiagnostics(5, 0, 0, 0, 0, 0, 5),
        scoring=ScoringDiagnostics(5, 58, 40, 49.0, 5, 0, 0),
    )
    message = resolve_empty_message(diagnostics, fit_threshold=60)
    assert "Se evaluaron 5 ofertas" in message
    assert "58" in message
    assert "umbral 60" in message


def test_resolve_empty_message_when_nothing_identified() -> None:
    diagnostics = SelectionDiagnostics(
        collection=CollectionDiagnostics(0, 0, 0, 0, 0, 0, 0),
        scoring=ScoringDiagnostics(0, None, None, None, 0, 0, 0),
    )
    message = resolve_empty_message(diagnostics, fit_threshold=60)
    assert "No se identificó ninguna oferta" in message
    assert "umbral" not in message


def test_resolve_empty_message_when_only_incomplete() -> None:
    diagnostics = SelectionDiagnostics(
        collection=CollectionDiagnostics(8, 2, 0, 0, 6, 0, 0),
        scoring=ScoringDiagnostics(0, None, None, None, 0, 0, 0),
    )
    message = resolve_empty_message(diagnostics, fit_threshold=60)
    assert "identificaron 8" in message
    assert "ficha ilegible" in message
