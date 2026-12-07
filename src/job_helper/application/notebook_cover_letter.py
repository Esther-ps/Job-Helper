"""Interfaz de cartas de presentación en Jupyter (ipywidgets)."""

from __future__ import annotations

from pathlib import Path

import ipywidgets as widgets
from IPython.display import display

from job_helper.application.cover_letter_errors import (
    CoverLetterServiceError,
    user_message_for_cover_letter_exception,
)
from job_helper.application.cover_letter_export import (
    default_cover_letter_path,
    export_cover_letter_markdown,
)
from job_helper.application.cover_letter_generator import (
    CoverLetterInsufficientInfo,
    CoverLetterText,
)
from job_helper.application.cover_letter_service import (
    CoverLetterRequest,
    generate_cover_letter,
)
from job_helper.application.notebook_clipboard import (
    copy_text_to_system_clipboard,
    system_clipboard_available,
)
from job_helper.application.notebook_cover_letter_session import CoverLetterSessionStore
from job_helper.application.notebook_safe_text import safe_notebook_html_paragraph
from job_helper.domain.offer_fit import OfferFit


def should_request_cover_letter_generation(
    *,
    regenerate: bool,
    has_draft: bool,
) -> bool:
    """Evita llamar a Groq si ya hay borrador y no se pidió regenerar."""
    if regenerate:
        return True
    return not has_draft


class _CoverLetterAppPort:
    """Protocolo mínimo que debe exponer JobHelperApp para esta UI."""

    data_dir: Path

    def load_criteria(self): ...

    def load_profile_text(self) -> str: ...

    def cover_letter_template_text(self) -> str: ...

    def open_cover_letter_generator(self): ...

    def list_cover_letter_offers(self, view) -> tuple[OfferFit, ...]: ...


def display_cover_letter_workspace(app: _CoverLetterAppPort, view) -> None:
    offers = app.list_cover_letter_offers(view)
    if not offers:
        display(
            widgets.HTML(
                "<p><em>No hay ofertas en la selección para generar cartas.</em></p>",
            ),
        )
        return
    session = CoverLetterSessionStore()
    options = [
        (f"{fit.offer.title} ({fit.offer.company or 'sin empresa'})", index)
        for index, fit in enumerate(offers)
    ]
    selector = widgets.Dropdown(
        options=options,
        description="Oferta:",
        style={"description_width": "initial"},
        layout=widgets.Layout(width="98%"),
    )
    draft = widgets.Textarea(
        value="",
        placeholder="La carta editable aparecerá aquí…",
        layout=widgets.Layout(width="98%", height="220px"),
    )
    pending = widgets.Textarea(
        value="",
        placeholder="Nueva versión generada (sin sustituir tu borrador)…",
        layout=widgets.Layout(width="98%", height="160px"),
        disabled=True,
    )
    status = widgets.HTML(value="")
    overwrite = widgets.Checkbox(
        value=False,
        description="Confirmo sobrescribir si el fichero ya existe",
        indent=False,
        layout=widgets.Layout(display="none"),
    )
    export_info = widgets.HTML(value="")

    generate_btn = widgets.Button(description="Generar carta", button_style="primary")
    regen_btn = widgets.Button(description="Regenerar")
    apply_btn = widgets.Button(
        description="Usar nueva versión en el borrador",
        button_style="info",
        layout=widgets.Layout(display="none"),
    )
    copy_btn = widgets.Button(description="Copiar borrador")
    export_btn = widgets.Button(description="Exportar Markdown")

    _current_oid: dict[str, str | None] = {"id": None}

    def _current_fit() -> OfferFit:
        return offers[selector.value]

    def _current_id() -> str:
        return _current_fit().offer.linkedin_id

    def _set_status(message: str, *, error: bool = False) -> None:
        status.value = safe_notebook_html_paragraph(message, error=error)

    def _persist_current() -> None:
        oid = _current_oid["id"]
        if oid is not None:
            session.save(oid, draft=draft.value, pending=pending.value)

    def _restore_for(oid: str) -> None:
        state = session.load(oid)
        draft.value = state.draft
        pending.value = state.pending
        apply_btn.layout.display = "inline-flex" if state.pending.strip() else "none"

    def _update_export_hint() -> None:
        path = default_cover_letter_path(app.data_dir, _current_id())
        export_info.value = f"<p><small>Exporta a: {path}</small></p>"
        overwrite.layout.display = "block" if path.is_file() else "none"
        overwrite.value = False

    def _generator_or_error():
        generator = app.open_cover_letter_generator()
        if generator is None:
            raise CoverLetterServiceError(
                "Groq no está configurado. Añade GROQ_API_KEY y GROQ_MODEL al .env "
                "para generar cartas."
            )
        return generator

    def _run_generation(*, regenerate: bool) -> None:
        if not should_request_cover_letter_generation(
            regenerate=regenerate,
            has_draft=bool(draft.value.strip()),
        ):
            _set_status(
                "Ya hay un borrador. Usa «Regenerar» para otra versión "
                "sin perder tus ediciones.",
                error=True,
            )
            return
        try:
            generator = _generator_or_error()
            outcome = generate_cover_letter(
                CoverLetterRequest(
                    fit=_current_fit(),
                    criteria=app.load_criteria(),
                    profile_text=app.load_profile_text(),
                    template_reference=app.cover_letter_template_text(),
                ),
                generator=generator,
            )
        except CoverLetterServiceError as exc:
            _set_status(user_message_for_cover_letter_exception(exc), error=True)
            return
        except Exception as exc:
            _set_status(user_message_for_cover_letter_exception(exc), error=True)
            return
        if isinstance(outcome, CoverLetterInsufficientInfo):
            _set_status(outcome.message, error=True)
            return
        assert isinstance(outcome, CoverLetterText)
        if regenerate:
            pending.value = outcome.markdown
            apply_btn.layout.display = "inline-flex"
            _persist_current()
            _set_status(
                "Nueva versión generada. Tu borrador no ha cambiado; "
                "puedes aplicarla cuando quieras.",
            )
            return
        draft.value = outcome.markdown
        pending.value = ""
        apply_btn.layout.display = "none"
        _persist_current()
        _set_status("Carta generada. Revísala y edítala antes de usarla.")

    def _on_generate(_btn: widgets.Button) -> None:
        _run_generation(regenerate=False)

    def _on_regenerate(_btn: widgets.Button) -> None:
        _run_generation(regenerate=True)

    def _on_apply(_btn: widgets.Button) -> None:
        if pending.value.strip():
            draft.value = pending.value
            pending.value = ""
            apply_btn.layout.display = "none"
            _persist_current()
            _set_status("Borrador actualizado con la nueva versión.")

    def _on_copy(_btn: widgets.Button) -> None:
        text = draft.value
        if not text.strip():
            _set_status("No hay texto en el borrador para copiar.", error=True)
            return
        if not copy_text_to_system_clipboard(text):
            hint = (
                "La copia automática no está disponible en este entorno (p. ej. "
                "Jupyter en Docker). Selecciona el borrador y usa Ctrl+C."
                if not system_clipboard_available()
                else "No se pudo copiar al portapapeles. Selecciona el texto y "
                "usa Ctrl+C manualmente."
            )
            _set_status(hint, error=True)
            return
        _set_status("Borrador copiado al portapapeles.")

    def _on_export(_btn: widgets.Button) -> None:
        path = default_cover_letter_path(app.data_dir, _current_id())
        try:
            export_cover_letter_markdown(
                path,
                draft.value,
                allow_overwrite=overwrite.value,
            )
        except CoverLetterServiceError as exc:
            overwrite.value = False
            _set_status(exc.message, error=True)
            return
        _set_status(f"Carta exportada a {path}.")
        _update_export_hint()

    def _on_select_change(change) -> None:
        del change
        _persist_current()
        _current_oid["id"] = _current_id()
        _restore_for(_current_oid["id"])
        status.value = ""
        _update_export_hint()

    generate_btn.on_click(_on_generate)
    regen_btn.on_click(_on_regenerate)
    apply_btn.on_click(_on_apply)
    copy_btn.on_click(_on_copy)
    export_btn.on_click(_on_export)
    selector.observe(_on_select_change, names="value")

    _current_oid["id"] = _current_id()
    _restore_for(_current_oid["id"])
    _update_export_hint()
    box = widgets.VBox(
        [
            widgets.HTML("<h3>Carta de presentación</h3>"),
            widgets.HTML(
                "<p><small>Generación bajo demanda; no envía candidaturas. "
                "La carta no incluye tus datos de contacto: añádelos tú al usarla."
                "</small></p>",
            ),
            selector,
            widgets.HBox([generate_btn, regen_btn, apply_btn, copy_btn, export_btn]),
            draft,
            pending,
            overwrite,
            export_info,
            status,
        ],
    )
    display(box)
