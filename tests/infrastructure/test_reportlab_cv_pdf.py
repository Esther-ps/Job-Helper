"""Renderizado PDF del CV con ReportLab (sin red)."""

from __future__ import annotations

import re
import zlib

import pytest
from reportlab.lib.rl_accel import asciiBase85Decode

from job_helper.domain.adapted_cv import (
    AdaptedCv,
    AdaptedCvContent,
    CvExperienceEntry,
    CvModelIdentity,
    CvSkillGroup,
)
from job_helper.infrastructure.storage.reportlab_cv_pdf import (
    HEADING_COLOR,
    ReportLabCvPdfRenderer,
)


def _pdf_rgb_operand(value: float) -> str:
    text = f"{value:.6f}".rstrip("0").rstrip(".")
    return text[1:] if text.startswith("0.") else text


_EXPECTED_HEADING_RG = (
    f"{_pdf_rgb_operand(HEADING_COLOR[0])} "
    f"{_pdf_rgb_operand(HEADING_COLOR[1])} "
    f"{_pdf_rgb_operand(HEADING_COLOR[2])} rg"
)


def _pdf_page_operators(pdf: bytes) -> str:
    for mobj in re.finditer(
        rb"\d+ 0 obj\s*<<.*?>>\s*stream\r?\n(.*?)endstream",
        pdf,
        re.DOTALL,
    ):
        raw = mobj.group(1)
        try:
            if raw.rstrip().endswith(b"~>"):
                payload = asciiBase85Decode(raw)
                data = zlib.decompress(payload)
            else:
                data = zlib.decompress(raw)
        except (zlib.error, AssertionError, ValueError):
            continue
        text = data.decode("latin-1", errors="replace")
        if " Tj" in text:
            return text
    pytest.fail("no se encontró flujo de contenido de página en el PDF")


def _sample_cv() -> AdaptedCv:
    return AdaptedCv(
        identity=CvModelIdentity(
            full_name="Ada Martín",
            contact_lines=("ada.martin.ejemplo@correo.test",),
        ),
        content=AdaptedCvContent(
            professional_title="Desarrolladora backend",
            profile_bullets=("Python y APIs REST.",),
            experience=(
                CvExperienceEntry(
                    role="Backend",
                    company="Demo",
                    period="2022 – actualidad",
                    highlights=("Servicios en Python.",),
                ),
            ),
            skill_groups=(CvSkillGroup(category="Backend", skills=("Python",)),),
            education=("Grado en Informática",),
            languages=("Español — nativo",),
        ),
    )


def test_pdf_has_text_and_heading_color() -> None:
    pdf = ReportLabCvPdfRenderer().render(
        _sample_cv(),
        photo_path=None,
        output_language="español",
    )

    assert pdf.startswith(b"%PDF-")
    operators = _pdf_page_operators(pdf)

    for fragment in (
        "Ada Mart",  # WinAnsi: í como \\355 en el literal PDF
        "Desarrolladora backend",
        "Perfil",
        "Experiencia",
        "Aptitudes",
        "Formaci",
        "Idiomas",
        "Python",
    ):
        assert fragment in operators

    assert _EXPECTED_HEADING_RG in operators


def test_pdf_english_section_headings() -> None:
    pdf = ReportLabCvPdfRenderer().render(
        _sample_cv(),
        photo_path=None,
        output_language="inglés",
    )
    operators = _pdf_page_operators(pdf)
    assert "Profile" in operators
    assert "Experience" in operators
    assert "Perfil" not in operators
