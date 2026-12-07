"""Renderizado HTML de la selección diaria para Jupyter Notebook."""

from __future__ import annotations

import html
import statistics
from dataclasses import dataclass

from job_helper.application.daily_offer_selection import (
    RUN_RESULT_FAILED,
    DailySelectionResult,
    _format_list_field,
    _format_text_field,
)
from job_helper.application.notebook_environment import (
    ComponentHealth,
    ComponentStatus,
    EnvironmentReport,
)
from job_helper.application.offer_link import safe_offer_href
from job_helper.application.selection_diagnostics import (
    DetailDiscardEntry,
    SelectionDiagnostics,
    outcome_headline,
)
from job_helper.domain.dimension_status import (
    DimensionValueStatus,
    OfferDimensionStatuses,
    ScoringReliability,
)
from job_helper.domain.job_detail_discard import discard_reason_label
from job_helper.domain.job_offer import WorkModality
from job_helper.domain.offer_fit import (
    ExplanationStatus,
    OfferDimensionScores,
    OfferFit,
)

_RUN_RESULT_LABELS: dict[str, str] = {
    "completed": "Completada",
    "completed_empty": "Completada sin ofertas válidas",
    "completed_partial": "Completada parcialmente (límites de volumen)",
    "failed": "Fallida",
}

_DIMENSION_LABELS: dict[str, str] = {
    "stack_fit": "Encaje técnico",
    "seniority": "Nivel de experiencia (seniority)",
    "modality_and_location": "Modalidad y ubicación",
    "salary": "Salario",
    "company_trust": "Confianza en la empresa",
    "company_size": "Tamaño de empresa",
}

_MODALITY_LABELS: dict[WorkModality, str] = {
    WorkModality.REMOTE: "Remoto",
    WorkModality.HYBRID: "Híbrido",
    WorkModality.ONSITE: "Presencial",
    WorkModality.UNKNOWN: "Sin especificar",
}

_STYLE = """
<style>
.jh-wrap { font-family: "Segoe UI", system-ui, sans-serif; color: #1a1a1a; }
.jh-banner { background: #f4f6f8; border-left: 4px solid #2563eb; padding: 1rem 1.25rem;
  margin: 1rem 0; border-radius: 4px; }
.jh-summary {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 0.75rem; margin: 1rem 0;
}
.jh-metric { background: #fff; border: 1px solid #e5e7eb; border-radius: 6px;
  padding: 0.75rem 1rem; }
.jh-metric strong { display: block; font-size: 1.25rem; color: #111827; }
.jh-metric span { font-size: 0.85rem; color: #6b7280; }
.jh-card { border: 1px solid #e5e7eb; border-radius: 8px; padding: 1rem 1.25rem;
  margin: 1rem 0; background: #fff; box-shadow: 0 1px 2px rgba(0,0,0,0.04); }
.jh-card h3 { margin: 0 0 0.35rem; font-size: 1.15rem; }
.jh-meta { color: #4b5563; font-size: 0.9rem; margin-bottom: 0.75rem; }
.jh-score-total { font-size: 1.1rem; font-weight: 600; color: #2563eb; }
.jh-dim { margin: 0.35rem 0; }
.jh-dim-label { font-size: 0.82rem; color: #374151; }
.jh-bar-bg { background: #e5e7eb; border-radius: 4px; height: 8px; overflow: hidden; }
.jh-bar-fill { background: linear-gradient(90deg, #3b82f6, #2563eb); height: 100%; }
.jh-section { margin-top: 0.85rem; }
.jh-section h4 { margin: 0 0 0.35rem; font-size: 0.95rem; color: #111827; }
.jh-muted { color: #6b7280; font-style: italic; }
.jh-list { margin: 0.25rem 0 0 1.1rem; padding: 0; }
.jh-env table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }
.jh-env td, .jh-env th {
  border: 1px solid #e5e7eb; padding: 0.5rem 0.65rem; text-align: left;
}
.jh-env th { background: #f9fafb; }
.jh-alert { background: #fef3c7; border-left: 4px solid #f59e0b; padding: 0.75rem 1rem;
  margin: 0.75rem 0; border-radius: 4px; }
.jh-error { background: #fef2f2; border-left: 4px solid #dc2626; padding: 0.75rem 1rem;
  margin: 0.75rem 0; border-radius: 4px; }
.jh-dim-unknown .jh-bar-fill { background: #9ca3af; }
.jh-dim-tag { font-size: 0.75rem; color: #6b7280; margin-left: 0.35rem; }
</style>
"""


@dataclass(frozen=True, slots=True)
class SelectionSummary:
    """Métricas agregadas de la selección mostrada en el notebook."""

    count: int
    max_score: int | None
    average_score: float | None
    fit_threshold: int
    run_result: str | None
    run_result_label: str


def build_selection_summary(
    result: DailySelectionResult,
    *,
    fit_threshold: int,
    run_result: str | None,
    run_result_from_log: bool = True,
) -> SelectionSummary:
    scores = [fit.score for fit in result.offers]
    max_score = max(scores) if scores else None
    average = statistics.mean(scores) if scores else None
    label = _RUN_RESULT_LABELS.get(run_result or "", "Estado no disponible")
    if not run_result_from_log:
        label = f"{label} (inferido de esta ejecución)"
    return SelectionSummary(
        count=len(result.offers),
        max_score=max_score,
        average_score=average,
        fit_threshold=fit_threshold,
        run_result=run_result,
        run_result_label=label,
    )


def render_loading_html(*, message: str = "Ejecutando búsqueda…") -> str:
    return (
        f"{_STYLE}<div class='jh-wrap'>"
        f"<div class='jh-banner'><strong>{html.escape(message)}</strong> "
        "<span>Por favor, espera a que termine.</span></div></div>"
    )


def render_info_html(message: str) -> str:
    return (
        f"{_STYLE}<div class='jh-wrap'>"
        f"<div class='jh-banner'>{html.escape(message)}</div></div>"
    )


def render_error_html(message: str) -> str:
    return (
        f"{_STYLE}<div class='jh-wrap'>"
        f"<div class='jh-error'>{html.escape(message)}</div></div>"
    )


def render_environment_html(report: EnvironmentReport) -> str:
    rows = "".join(_component_row(item) for item in report.components)
    status = (
        "Entorno listo para ejecutar."
        if report.ready
        else "Hay problemas que debes resolver antes de ejecutar."
    )
    messages = "".join(
        f'<div class="jh-alert">{html.escape(msg)}</div>' for msg in report.messages
    )
    return (
        f"{_STYLE}<div class='jh-wrap jh-env'>"
        f"<div class='jh-banner'><strong>{html.escape(status)}</strong></div>"
        f"{messages}"
        "<table><thead><tr><th>Componente</th><th>Estado</th><th>Detalle</th></tr></thead>"
        f"<tbody>{rows}</tbody></table></div>"
    )


def render_selection_html(
    result: DailySelectionResult,
    *,
    summary: SelectionSummary,
    error_message: str | None = None,
    partial: bool = False,
    historical_offers: tuple[OfferFit, ...] = (),
    recovered_from_history: bool = False,
    groq_ready: bool = False,
) -> str:
    parts = [_STYLE, "<div class='jh-wrap'>"]
    if error_message:
        parts.append(f"<div class='jh-error'>{html.escape(error_message)}</div>")
    if not result.has_offers and result.diagnostics.scoring.scored > 0:
        parts.append(
            "<div class='jh-alert'>Se puntuaron ofertas en esta pasada, pero "
            "ninguna superó el umbral actual.</div>"
        )
    elif historical_offers:
        parts.append(
            "<div class='jh-alert'>La sección <strong>Historial</strong> es solo "
            "consulta; no forma parte de la shortlist ni de las métricas de esta "
            "pasada.</div>"
        )
    if partial and result.has_offers:
        parts.append(
            "<div class='jh-alert'>La ejecución calculó ofertas, pero no se cerró "
            "por completo. Revisa el mensaje anterior antes de confiar en el "
            "estado.</div>"
        )
    parts.append(_render_summary_block(summary))
    parts.append(_render_diagnostics_block(result.diagnostics, summary.fit_threshold))
    discards = result.diagnostics.collection.detail_discards
    if discards:
        parts.append(_render_detail_discards_block(discards))
    if summary.run_result == RUN_RESULT_FAILED and not result.has_offers:
        parts.append(
            "<div class='jh-error'>La búsqueda no se completó correctamente. "
            "Revisa el mensaje anterior y la configuración.</div>"
        )
    elif not result.has_offers:
        empty = result.empty_message or (
            f"Sin ofertas en la shortlist (umbral {summary.fit_threshold})."
        )
        parts.append(
            f"<div class='jh-banner'><strong>Búsqueda completada.</strong> "
            f"{html.escape(empty)}</div>"
        )
    else:
        for fit in result.offers:
            parts.append(_safe_render_offer_card(fit, groq_ready=groq_ready))
    if historical_offers:
        parts.append(
            "<h3 style='margin-top:1.25rem;font-size:1.05rem'>Historial "
            "(no es el resultado de esta pasada)</h3>"
        )
        for fit in historical_offers:
            parts.append(
                _safe_render_offer_card(
                    fit,
                    groq_ready=groq_ready,
                    historical=True,
                )
            )
    parts.append("</div>")
    return "".join(parts)


def _safe_render_offer_card(
    fit: OfferFit,
    *,
    groq_ready: bool = False,
    historical: bool = False,
) -> str:
    try:
        return _render_offer_card(fit, groq_ready=groq_ready, historical=historical)
    except Exception:
        title = html.escape(fit.offer.title)
        return (
            "<div class='jh-card'>"
            f"<h3>{title}</h3>"
            "<p class='jh-muted'>No se pudo mostrar el detalle completo de esta "
            "oferta; el resto de la selección sigue disponible.</p>"
            "</div>"
        )


def _component_row(item: ComponentStatus) -> str:
    health_labels = {
        ComponentHealth.OK: "Correcto",
        ComponentHealth.MISSING: "Falta",
        ComponentHealth.MISCONFIGURED: "Incorrecto",
        ComponentHealth.BLOCKED: "Bloqueado",
        ComponentHealth.OPTIONAL_OFF: "Opcional (inactivo)",
        ComponentHealth.OPTIONAL_READY: "Opcional (listo)",
    }
    label = health_labels.get(item.health, item.health.value)
    return (
        "<tr>"
        f"<td>{html.escape(item.name)}</td>"
        f"<td>{html.escape(label)}</td>"
        f"<td>{html.escape(item.detail)}</td>"
        "</tr>"
    )


def _render_diagnostics_block(
    diagnostics: SelectionDiagnostics,
    fit_threshold: int,
) -> str:
    collection = diagnostics.collection
    scoring = diagnostics.scoring
    avg_display = (
        f"{scoring.average_score:.1f}" if scoring.average_score is not None else "—"
    )
    min_display = str(scoring.min_score) if scoring.min_score is not None else "—"
    max_display = str(scoring.max_score) if scoring.max_score is not None else "—"
    headline = outcome_headline(diagnostics)
    rows = [
        ("Motivo resumido", headline),
        ("Ofertas identificadas", str(collection.cards_identified)),
        ("Ya puntuadas antes", str(collection.skipped_already_scored)),
        (
            "Excluidas por criterios (historial)",
            str(collection.skipped_excluded_criteria),
        ),
        (
            "Descartadas por exclusiones",
            str(collection.excluded_on_card + collection.excluded_after_enrich),
        ),
        ("Ficha ilegible o sin descripción", str(collection.incomplete_detail)),
        ("Ofertas recogidas para puntuar", str(collection.collected)),
        ("Ofertas puntuadas", str(scoring.scored)),
        ("Puntuación mínima (todas)", min_display),
        ("Puntuación media (todas)", avg_display),
        ("Puntuación máxima (todas)", max_display),
        (
            "Por debajo del umbral",
            f"{scoring.below_threshold} (umbral {fit_threshold})",
        ),
        ("Seleccionadas en shortlist", str(scoring.selected)),
        ("Re-puntuadas desde SQLite", str(scoring.rescored_from_store)),
    ]
    body = "".join(
        f"<tr><td>{html.escape(label)}</td><td>{html.escape(value)}</td></tr>"
        for label, value in rows
    )
    return (
        "<div class='jh-env' style='margin:1rem 0'>"
        "<h3 style='margin:0 0 0.5rem;font-size:1rem'>Diagnóstico de la pasada</h3>"
        "<table><thead><tr><th>Indicador</th><th>Valor</th></tr></thead>"
        f"<tbody>{body}</tbody></table></div>"
    )


def _render_detail_discards_block(discards: tuple[DetailDiscardEntry, ...]) -> str:
    rows = "".join(
        "<tr>"
        f"<td>{html.escape(entry.linkedin_id)}</td>"
        f"<td>{html.escape(discard_reason_label(entry.reason))}</td>"
        "</tr>"
        for entry in discards
    )
    return (
        "<div class='jh-env' style='margin:1rem 0'>"
        "<h3 style='margin:0 0 0.5rem;font-size:1rem'>Fichas descartadas "
        "(solo id y motivo)</h3>"
        "<table><thead><tr><th>Id oferta</th><th>Motivo</th></tr></thead>"
        f"<tbody>{rows}</tbody></table></div>"
    )


def _render_summary_block(summary: SelectionSummary) -> str:
    avg_display = (
        f"{summary.average_score:.1f}" if summary.average_score is not None else "—"
    )
    max_display = str(summary.max_score) if summary.max_score is not None else "—"
    return (
        "<div class='jh-summary'>"
        f"<div class='jh-metric'><strong>{summary.count}</strong>"
        "<span>Ofertas seleccionadas</span></div>"
        f"<div class='jh-metric'><strong>{max_display}</strong>"
        "<span>Mayor puntuación</span></div>"
        f"<div class='jh-metric'><strong>{avg_display}</strong>"
        "<span>Media de la selección</span></div>"
        f"<div class='jh-metric'><strong>{summary.fit_threshold}</strong>"
        "<span>Umbral mínimo</span></div>"
        "<div class='jh-metric'><strong>"
        f"{html.escape(summary.run_result_label)}</strong>"
        "<span>Estado de la ejecución</span></div>"
        "</div>"
    )


def _render_offer_card(
    fit: OfferFit,
    *,
    groq_ready: bool = False,
    historical: bool = False,
) -> str:
    from job_helper.domain.work_modality_inference import enrich_offer_modality

    offer = fit.offer
    display_modality = enrich_offer_modality(
        modality=offer.modality,
        title=offer.title,
        description=offer.description,
    )
    if display_modality is WorkModality.UNKNOWN:
        modality = _meta_field("", missing_label="Modalidad no disponible")
    else:
        modality = html.escape(
            _MODALITY_LABELS.get(display_modality, display_modality.value)
        )
    safe_href = safe_offer_href(offer.url)
    title = html.escape(offer.title)
    company = _meta_field(offer.company, missing_label="Empresa no disponible")
    location = _meta_field(offer.location, missing_label="Ubicación no disponible")
    dims_html = _render_dimensions(fit.dimension_scores, fit.dimension_statuses)
    reliability_html = _render_scoring_reliability(fit, historical=historical)
    explanation = _render_text_section(
        "Explicación del encaje",
        _format_text_field(
            fit.explanation,
            status=fit.explanation_fields.explanation,
        ),
        status=fit.explanation_fields.explanation,
        groq_ready=groq_ready,
    )
    strengths = _render_list_section(
        "Fortalezas del candidato",
        _format_list_field(fit.strengths, status=fit.explanation_fields.strengths),
        status=fit.explanation_fields.strengths,
        groq_ready=groq_ready,
    )
    gaps = _render_list_section(
        "Requisitos no cubiertos",
        _format_list_field(
            fit.unmet_requirements,
            status=fit.explanation_fields.unmet_requirements,
        ),
        status=fit.explanation_fields.unmet_requirements,
        groq_ready=groq_ready,
    )
    card_class = "jh-card jh-card-history" if historical else "jh-card"
    return (
        f"<div class='{card_class}'>"
        f"<h3>{title}</h3>"
        f"<div class='jh-meta'>{company} · {location} · {modality}</div>"
        f"<div class='jh-score-total'>Puntuación total: {fit.score} / 100</div>"
        f"{reliability_html}"
        f"{_render_offer_link(safe_href)}"
        f"{dims_html}"
        f"{explanation}{strengths}{gaps}"
        "</div>"
    )


def _render_offer_link(safe_href: str | None) -> str:
    if safe_href is None:
        return (
            "<p class='jh-muted'>Enlace no disponible "
            "(URL no segura o no permitida).</p>"
        )
    escaped = html.escape(safe_href, quote=True)
    return (
        f"<p><a href='{escaped}' target='_blank' rel='noopener noreferrer'>"
        "Ver oferta original</a></p>"
    )


def _meta_field(value: str, *, missing_label: str) -> str:
    if value.strip():
        return html.escape(value.strip())
    return f"<span class='jh-muted'>{html.escape(missing_label)}</span>"


def _render_scoring_reliability(
    fit: OfferFit,
    *,
    historical: bool = False,
) -> str:
    if historical:
        return (
            "<div class='jh-alert'>Entrada de <strong>historial</strong>; no forma "
            "parte de la shortlist de esta pasada.</div>"
        )
    reliability = fit.scoring_reliability
    if not fit.scoring_fingerprint:
        return (
            "<div class='jh-alert'>Puntuación guardada con la rúbrica o perfil "
            "anteriores. Vuelve a ejecutar la selección para alinear con las "
            "reglas actuales.</div>"
        )
    if reliability is ScoringReliability.HIGH:
        return ""
    if reliability is ScoringReliability.LEGACY:
        return (
            "<div class='jh-alert'>Puntuación guardada con la rúbrica anterior. "
            "Ejecuta de nuevo la selección para recalcular con las reglas "
            "actuales.</div>"
        )
    return (
        "<div class='jh-alert'>La puntuación depende de muchos datos no disponibles "
        "en la ficha; interpreta el total con cautela.</div>"
    )


def _dimension_status_label(status: DimensionValueStatus) -> str:
    if status is DimensionValueStatus.EVALUATED:
        return ""
    if status is DimensionValueStatus.LEGACY:
        return " (rúbrica anterior)"
    return " (sin dato)"


def _render_dimensions(
    dims: OfferDimensionScores,
    statuses: OfferDimensionStatuses,
) -> str:
    rows: list[str] = []
    for field, label in _DIMENSION_LABELS.items():
        value = getattr(dims, field)
        status = getattr(statuses, field)
        width = max(0, min(100, value))
        tag = _dimension_status_label(status)
        dim_class = (
            "jh-dim jh-dim-unknown"
            if status is not DimensionValueStatus.EVALUATED
            else "jh-dim"
        )
        tag_html = (
            f"<span class='jh-dim-tag'>{html.escape(tag.strip())}</span>" if tag else ""
        )
        rows.append(
            f"<div class='{dim_class}'>"
            f"<div class='jh-dim-label'>{html.escape(label)}: {value}{tag_html}</div>"
            "<div class='jh-bar-bg'>"
            f"<div class='jh-bar-fill' style='width:{width}%'></div>"
            "</div></div>"
        )
    return (
        "<div class='jh-section'><h4>Puntuación por dimensiones</h4>"
        + "".join(rows)
        + "</div>"
    )


def _render_text_section(
    title: str,
    text: str,
    *,
    status: ExplanationStatus,
    groq_ready: bool = False,
) -> str:
    body = _body_from_display(text, status=status, groq_ready=groq_ready)
    return f"<div class='jh-section'><h4>{html.escape(title)}</h4>{body}</div>"


def _render_list_section(
    title: str,
    block: str,
    *,
    status: ExplanationStatus,
    groq_ready: bool = False,
) -> str:
    if block.strip() == "(sin evaluar)":
        label = html.escape(
            _explanation_pending_label(status, groq_ready=groq_ready),
        )
        body = f"<p class='jh-muted'>{label}</p>"
    elif block.strip() in {"(ninguno)", "(sin explicación)"}:
        body = "<p class='jh-muted'>Ninguno</p>"
    elif "descartada por validación" in block:
        body = "<p class='jh-muted'>Descartada por validación</p>"
    else:
        items = [
            line.strip().removeprefix("-").strip()
            for line in block.splitlines()
            if line.strip().startswith("-")
        ]
        if items:
            lis = "".join(f"<li>{html.escape(item)}</li>" for item in items)
            body = f"<ul class='jh-list'>{lis}</ul>"
        else:
            body = f"<p>{html.escape(block)}</p>"
    return f"<div class='jh-section'><h4>{html.escape(title)}</h4>{body}</div>"


def _explanation_pending_label(
    status: ExplanationStatus,
    *,
    groq_ready: bool,
) -> str:
    if status is ExplanationStatus.REJECTED:
        return "Respuesta de Groq descartada por validación de seguridad"
    if status is ExplanationStatus.PARTIALLY_REJECTED:
        return "Parte de la respuesta de Groq se descartó por validación"
    if status is ExplanationStatus.GENERATION_FAILED:
        return (
            "La petición a Groq falló; se reintentará en la siguiente pasada "
            "con Groq configurado"
        )
    if status is ExplanationStatus.NOT_EVALUATED and not groq_ready:
        return "Sin evaluar (Groq no configurado en el entorno del kernel)"
    if status is ExplanationStatus.NOT_EVALUATED:
        return "Sin evaluar (aún no se solicitó explicación en esta pasada)"
    return "Sin evaluar"


def _body_from_display(
    text: str,
    *,
    status: ExplanationStatus,
    groq_ready: bool = False,
) -> str:
    if status is ExplanationStatus.NOT_EVALUATED or text == "(sin evaluar)":
        label = _explanation_pending_label(status, groq_ready=groq_ready)
        return f"<p class='jh-muted'>{html.escape(label)}</p>"
    if status is ExplanationStatus.GENERATION_FAILED:
        label = _explanation_pending_label(status, groq_ready=groq_ready)
        return f"<p class='jh-muted'>{html.escape(label)}</p>"
    if "descartada por validación" in text:
        return "<p class='jh-muted'>Descartada por validación</p>"
    if text in {"(sin explicación)", "(ninguno)"}:
        return "<p class='jh-muted'>Ninguno</p>"
    return f"<p>{html.escape(text)}</p>"
