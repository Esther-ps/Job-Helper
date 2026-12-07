"""Historial del notebook separado del resultado actual."""

from __future__ import annotations

from tests.application.test_notebook_presenter import _fit

from job_helper.application.daily_offer_selection import DailySelectionResult
from job_helper.application.notebook_presenter import (
    build_selection_summary,
    render_selection_html,
)
from job_helper.application.selection_diagnostics import (
    CollectionDiagnostics,
    ScoringDiagnostics,
    SelectionDiagnostics,
)


def test_scored_below_threshold_shows_alert_not_history_merge() -> None:
    result = DailySelectionResult(
        offers=(),
        empty_message="Se evaluaron 2 ofertas; la mayor puntuación fue 54 (umbral 60).",
        diagnostics=SelectionDiagnostics(
            collection=CollectionDiagnostics(2, 0, 0, 0, 0, 2, 2),
            scoring=ScoringDiagnostics(2, 54, 46, 50.0, 2, 0, 0),
        ),
    )
    summary = build_selection_summary(
        result, fit_threshold=60, run_result="completed_empty"
    )
    html_out = render_selection_html(
        result,
        summary=summary,
        historical_offers=(_fit(score=70),),
        recovered_from_history=True,
    )
    assert summary.count == 0
    assert "Se puntuaron ofertas en esta pasada" in html_out
    assert "Historial" in html_out
