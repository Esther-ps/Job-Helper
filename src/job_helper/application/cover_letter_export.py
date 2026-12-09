"""Exportación local de cartas a Markdown."""

from __future__ import annotations

from job_helper.application.offer_document_export import (
    default_cover_letter_path as _default_cover_letter_path,
)
from job_helper.application.offer_document_export import (
    export_offer_markdown,
)

default_cover_letter_path = _default_cover_letter_path
export_cover_letter_markdown = export_offer_markdown
