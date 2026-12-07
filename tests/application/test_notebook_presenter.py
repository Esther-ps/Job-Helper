"""Presentación HTML del notebook."""

from __future__ import annotations

import pytest
from tests.uniform_dimension_scores import uniform_dimension_scores

from job_helper.application.daily_offer_selection import DailySelectionResult
from job_helper.application.notebook_environment import (
    ComponentHealth,
    ComponentStatus,
    EnvironmentReport,
)
from job_helper.application.notebook_presenter import (
    build_selection_summary,
    render_environment_html,
    render_selection_html,
)
from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.domain.offer_fit import (
    ExplanationFieldStatuses,
    ExplanationStatus,
    OfferDimensionScores,
    OfferFit,
    OfferScoreStatus,
)


def _offer(*, linkedin_id: str = "1", title: str = "Dev") -> JobOffer:
    return JobOffer(
        linkedin_id=linkedin_id,
        title=title,
        company="Acme",
        location="Madrid",
        modality=WorkModality.REMOTE,
        description="Python",
        salary_annual_eur=50_000,
        seniority="mid",
        contract_type="indefinido",
        sector="tech",
        url="https://example.com/job",
    )


def _fit(*, score: int = 80, title: str = "Dev") -> OfferFit:
    return OfferFit(
        offer=_offer(title=title),
        score=score,
        dimension_scores=uniform_dimension_scores(stack_fit=score, seniority=score),
        explanation="Encaje razonable",
        strengths=("Python",),
        unmet_requirements=(),
        status=OfferScoreStatus.SEEN,
        explanation_status=ExplanationStatus.EVALUATED,
        explanation_fields=ExplanationFieldStatuses.uniform(
            ExplanationStatus.EVALUATED
        ),
    )


def test_render_selection_escapes_html_in_title() -> None:
    fit = _fit(title="<script>alert(1)</script>")
    result = DailySelectionResult(offers=(fit,), empty_message="")
    summary = build_selection_summary(result, fit_threshold=70, run_result="completed")
    html_out = render_selection_html(result, summary=summary)
    assert "<script>" not in html_out
    assert "&lt;script&gt;" in html_out


def test_summary_metrics() -> None:
    result = DailySelectionResult(
        offers=(_fit(score=90), _fit(score=70, title="B")),
        empty_message="",
    )
    summary = build_selection_summary(
        result, fit_threshold=65, run_result="completed_partial"
    )
    assert summary.count == 2
    assert summary.max_score == 90
    assert summary.average_score == 80.0
    assert summary.run_result_label == "Completada parcialmente (límites de volumen)"


def test_groq_not_evaluated_renders_sin_evaluar() -> None:
    fit = OfferFit(
        offer=_offer(),
        score=75,
        dimension_scores=OfferDimensionScores(
            stack_fit=75,
            seniority=75,
            modality_and_location=75,
            salary=75,
            company_trust=75,
            company_size=75,
        ),
        explanation="",
        strengths=(),
        unmet_requirements=(),
        status=OfferScoreStatus.SEEN,
        explanation_fields=ExplanationFieldStatuses.uniform(
            ExplanationStatus.NOT_EVALUATED
        ),
    )
    result = DailySelectionResult(offers=(fit,), empty_message="")
    summary = build_selection_summary(result, fit_threshold=70, run_result="completed")
    html_out = render_selection_html(result, summary=summary)
    assert "Sin evaluar" in html_out


def test_render_selection_shows_recovered_shortlist_banner() -> None:
    fit = _fit()
    result = DailySelectionResult(offers=(fit,), empty_message="")
    summary = build_selection_summary(
        result, fit_threshold=60, run_result="completed_empty"
    )
    html_out = render_selection_html(
        result,
        summary=summary,
        recovered_from_history=True,
    )
    assert "historial" in html_out.lower()
    assert "jh-card" in html_out


def test_render_selection_lists_detail_discard_reasons() -> None:
    from job_helper.application.selection_diagnostics import (
        CollectionDiagnostics,
        DetailDiscardEntry,
        ScoringDiagnostics,
        SelectionDiagnostics,
    )

    result = DailySelectionResult(
        offers=(),
        empty_message="Se identificaron 2 ofertas, pero no se recogió ninguna.",
        diagnostics=SelectionDiagnostics(
            collection=CollectionDiagnostics(
                2,
                0,
                0,
                0,
                2,
                0,
                0,
                detail_discards=(
                    DetailDiscardEntry("111", "extraction_failed"),
                    DetailDiscardEntry("222", "content_unavailable"),
                ),
            ),
            scoring=ScoringDiagnostics(0, None, None, None, 0, 0, 0),
        ),
    )
    summary = build_selection_summary(
        result, fit_threshold=60, run_result="completed_empty"
    )
    html_out = render_selection_html(result, summary=summary)
    assert "Fichas descartadas" in html_out
    assert "111" in html_out
    assert "extracción" in html_out.lower()


def test_render_selection_includes_diagnostics_table() -> None:
    from job_helper.application.selection_diagnostics import (
        CollectionDiagnostics,
        ScoringDiagnostics,
        SelectionDiagnostics,
    )

    result = DailySelectionResult(
        offers=(),
        empty_message="Se identificaron 4 ofertas, pero no se recogió ninguna.",
        diagnostics=SelectionDiagnostics(
            collection=CollectionDiagnostics(4, 1, 0, 2, 1, 0, 0),
            scoring=ScoringDiagnostics(0, None, None, None, 0, 0, 0),
        ),
    )
    summary = build_selection_summary(
        result, fit_threshold=60, run_result="completed_empty"
    )
    html_out = render_selection_html(result, summary=summary)
    assert "Diagnóstico de la pasada" in html_out
    assert "Ofertas identificadas" in html_out
    assert "Ficha ilegible" in html_out


def test_failed_run_differs_from_completed_empty_banner() -> None:
    result = DailySelectionResult(
        offers=(),
        empty_message="Ninguna oferta alcanza el umbral mínimo de encaje (70).",
    )
    failed_summary = build_selection_summary(
        result, fit_threshold=70, run_result="failed"
    )
    empty_summary = build_selection_summary(
        result, fit_threshold=70, run_result="completed_empty"
    )
    failed_html = render_selection_html(result, summary=failed_summary)
    empty_html = render_selection_html(result, summary=empty_summary)
    assert "no se completó correctamente" in failed_html
    assert "Búsqueda completada" in empty_html
    assert "no se completó correctamente" not in empty_html


def test_partial_run_shows_offers_and_incomplete_banner() -> None:
    result = DailySelectionResult(offers=(_fit(),), empty_message="")
    summary = build_selection_summary(
        result,
        fit_threshold=70,
        run_result="failed",
        run_result_from_log=False,
    )
    html_out = render_selection_html(
        result,
        summary=summary,
        error_message="No se pudo cerrar la ejecución.",
        partial=True,
    )
    assert "jh-card" in html_out
    assert "no se cerró" in html_out
    assert "inferido" in html_out


def test_one_broken_offer_card_does_not_hide_others(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from job_helper.application import notebook_presenter as presenter_mod

    good = _fit(title="Buena")
    bad = _fit(title="Rota")
    result = DailySelectionResult(offers=(good, bad), empty_message="")
    summary = build_selection_summary(result, fit_threshold=70, run_result="completed")
    original = presenter_mod._render_offer_card
    call_count = 0

    def flaky(fit: OfferFit, **kwargs: object) -> str:
        nonlocal call_count
        call_count += 1
        if fit.offer.title == "Rota":
            raise ValueError("tarjeta rota")
        return original(fit, **kwargs)

    monkeypatch.setattr(presenter_mod, "_render_offer_card", flaky)
    html_out = render_selection_html(result, summary=summary)
    assert call_count == 2
    assert "Buena" in html_out
    assert "Rota" in html_out
    assert "resto de la selección" in html_out


def test_unsafe_offer_url_renders_without_link() -> None:
    fit = _fit()
    unsafe = fit.model_copy(
        update={"offer": fit.offer.model_copy(update={"url": "javascript:alert(1)"})}
    )
    result = DailySelectionResult(offers=(unsafe,), empty_message="")
    summary = build_selection_summary(result, fit_threshold=70, run_result="completed")
    html_out = render_selection_html(result, summary=summary)
    assert "javascript:" not in html_out
    assert "Enlace no disponible" in html_out


def test_loading_html_renders_message() -> None:
    from job_helper.application.notebook_presenter import render_loading_html

    html_out = render_loading_html(message="Ejecutando búsqueda…")
    assert "Ejecutando búsqueda" in html_out


def test_environment_report_renders_table() -> None:
    report = EnvironmentReport(
        ready=True,
        components=(
            ComponentStatus(
                name="SQLite",
                health=ComponentHealth.OK,
                detail="ok",
            ),
        ),
        messages=("Listo",),
    )
    html_out = render_environment_html(report)
    assert "jh-env" in html_out
    assert "Listo" in html_out
