"""Interfaz notebook: paquete de candidatura (carta + CV) y workspace de carta."""

from __future__ import annotations

from pathlib import Path

import ipywidgets as widgets
from IPython.display import display

from job_helper.application.notebook_cover_letter import display_cover_letter_workspace
from job_helper.application.notebook_safe_text import safe_notebook_message
from job_helper.application.offer_document_export import (
    default_cover_letter_path,
    default_cv_markdown_path,
    default_cv_pdf_path,
)
from job_helper.application.offer_documents import DocumentWriteResult
from job_helper.domain.offer_fit import OfferFit


class _OfferDocumentsAppPort:
    """Protocolo mínimo que debe exponer JobHelperApp para esta UI."""

    data_dir: Path

    def list_offer_document_fits(self, view) -> tuple[OfferFit, ...]: ...

    def list_cover_letter_offers(self, view) -> tuple[OfferFit, ...]: ...

    def generate_offer_documents_for_view(
        self,
        view,
        *,
        allow_overwrite: bool,
    ) -> tuple[DocumentWriteResult, ...]: ...

    def open_cover_letter_generator(self): ...

    def open_adapted_cv_generator(self): ...

    def groq_cover_letter_unavailable_message(self) -> str: ...


def groq_ready_for_offer_documents(app: _OfferDocumentsAppPort) -> bool:
    """True si al menos un generador Groq está disponible para el lote."""
    return (
        app.open_cover_letter_generator() is not None
        or app.open_adapted_cv_generator() is not None
    )


def offer_document_batch_blocked_reason(app: _OfferDocumentsAppPort) -> str | None:
    """Mensaje si el lote no debe llamar a Groq (prueba sin Groq o .env incompleto)."""
    if groq_ready_for_offer_documents(app):
        return None
    return app.groq_cover_letter_unavailable_message()


def any_offer_document_on_disk(data_dir: Path, fits: tuple[OfferFit, ...]) -> bool:
    for fit in fits:
        offer_id = fit.offer.linkedin_id
        paths = (
            default_cover_letter_path(data_dir, offer_id),
            default_cv_markdown_path(data_dir, offer_id),
            default_cv_pdf_path(data_dir, offer_id),
        )
        if any(path.is_file() for path in paths):
            return True
    return False


def _fit_title(fit: OfferFit) -> str:
    company = fit.offer.company or "sin empresa"
    return f"{fit.offer.title} ({company})"


def document_write_result_lines(result: DocumentWriteResult) -> list[str]:
    lines: list[str] = []
    if result.cover_letter_path:
        lines.append(f"Carta guardada en {result.cover_letter_path}")
    elif result.cover_letter_preserved:
        lines.append(
            "Carta: fichero existente conservado (sin sobrescritura). "
            "Marca la casilla de confirmación si quieres regenerarla."
        )
    elif result.cover_letter_insufficient:
        lines.append(f"Carta: {result.cover_letter_insufficient}")
    elif result.cover_letter_error:
        lines.append(f"Carta: {result.cover_letter_error}")

    if result.cv_path:
        lines.append(f"CV (Markdown) en {result.cv_path}")
    elif result.cv_markdown_preserved:
        lines.append(
            "CV (Markdown): fichero existente conservado (sin sobrescritura). "
            "Marca la casilla de confirmación si quieres regenerarlo."
        )
    elif result.cv_missing_model:
        lines.append(
            "CV: no hay currículum modelo. Copia cv.example.md a cv.md en la raíz."
        )
    elif result.cv_insufficient:
        lines.append(f"CV: {result.cv_insufficient}")
    elif result.cv_error:
        lines.append(f"CV: {result.cv_error}")

    if result.cv_pdf_path:
        lines.append(f"CV (PDF) en {result.cv_pdf_path}")
    elif result.cv_pdf_error:
        lines.append(f"PDF: {result.cv_pdf_error}")
    elif result.cv_pdf_preserved_stale:
        lines.append("PDF: hay un PDF anterior en disco que no se ha actualizado.")

    if not lines:
        lines.append("Sin cambios en disco para esta oferta.")
    return lines


def format_batch_results_html(
    results: tuple[DocumentWriteResult, ...],
    fits_by_id: dict[str, OfferFit],
) -> str:
    if not results:
        return "<p><em>No hay ofertas en el umbral para generar documentos.</em></p>"
    blocks: list[str] = []
    for result in results:
        fit = fits_by_id.get(result.linkedin_id)
        heading = _fit_title(fit) if fit is not None else result.linkedin_id
        items = "".join(
            f"<li>{safe_notebook_message(line)}</li>"
            for line in document_write_result_lines(result)
        )
        blocks.append(
            f"<p><strong>{safe_notebook_message(heading)}</strong></p><ul>{items}</ul>"
        )
    return "".join(blocks)


def display_offer_documents_workspace(app: _OfferDocumentsAppPort, view) -> None:
    """Lote ≥ umbral y workspace de carta (rutas `offers/`)."""
    qualifying = app.list_offer_document_fits(view)
    has_letter_workspace = bool(app.list_cover_letter_offers(view))

    batch_status = widgets.HTML(value="")
    overwrite = widgets.Checkbox(
        value=False,
        description="Confirmo sobrescribir ficheros ya existentes por oferta",
        indent=False,
        layout=widgets.Layout(
            display="none"
            if not any_offer_document_on_disk(app.data_dir, qualifying)
            else "flex",
        ),
    )
    generate_btn = widgets.Button(
        description="Generar paquete (carta + CV)",
        button_style="primary",
        layout=widgets.Layout(
            display="none" if not qualifying else "inline-flex",
        ),
    )

    def _on_generate(_btn: widgets.Button) -> None:
        blocked = offer_document_batch_blocked_reason(app)
        if blocked is not None:
            batch_status.value = (
                f"<p style='color:#dc2626'>{safe_notebook_message(blocked)}</p>"
            )
            return
        if not qualifying:
            batch_status.value = (
                "<p><em>Ninguna oferta alcanza el umbral de encaje.</em></p>"
            )
            return
        generate_btn.disabled = True
        batch_status.value = "<p><em>Generando documentos con Groq…</em></p>"
        try:
            results = app.generate_offer_documents_for_view(
                view,
                allow_overwrite=overwrite.value,
            )
        except Exception as exc:
            batch_status.value = (
                f"<p style='color:#dc2626'>{safe_notebook_message(str(exc))}</p>"
            )
        else:
            fits_by_id = {fit.offer.linkedin_id: fit for fit in qualifying}
            batch_status.value = format_batch_results_html(results, fits_by_id)
            overwrite.layout.display = (
                "flex"
                if any_offer_document_on_disk(app.data_dir, qualifying)
                else "none"
            )
            overwrite.value = False
        finally:
            generate_btn.disabled = False

    generate_btn.on_click(_on_generate)

    intro = (
        "<h3>Documentos de candidatura</h3>"
        "<p><small>Generación bajo demanda para ofertas con puntuación ≥ el umbral "
        "de <code>criteria</code>. Cada oferta usa "
        "<code>data/offers/{id}/</code> (o <code>data/notebook-prueba/offers/</code> "
        "en modo prueba): <code>cover-letter.md</code>, <code>cv.md</code> y "
        "<code>cv.pdf</code> si el PDF se genera. Un fallo en una oferta no detiene "
        "las demás. No envía candidaturas ni modifica puntuaciones.</small></p>"
    )
    if qualifying:
        offer_list = ", ".join(
            safe_notebook_message(_fit_title(fit)) for fit in qualifying
        )
        intro += f"<p>Ofertas en el lote ({len(qualifying)}): {offer_list}</p>"
    else:
        intro += (
            "<p><em>No hay ofertas por encima del umbral para el lote automático. "
            "Puedes seguir editando cartas oferta a oferta abajo si hay ofertas en la "
            "selección.</em></p>"
        )

    display(
        widgets.VBox(
            [
                widgets.HTML(intro),
                widgets.HBox([generate_btn, overwrite]),
                batch_status,
            ],
        ),
    )

    if has_letter_workspace:
        display_cover_letter_workspace(app, view)
    elif not qualifying:
        display(
            widgets.HTML(
                "<p><em>No hay ofertas en la selección para documentos.</em></p>",
            ),
        )
