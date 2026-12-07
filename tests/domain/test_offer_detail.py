"""Extracción pura del detalle por encabezados visibles (referencia Ventura)."""

from __future__ import annotations

from pathlib import Path

import pytest

from job_helper.domain.offer_detail import OfferDetail, extract_offer_detail

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "linkedin"


def test_detail_fixture_matches_section_boundaries() -> None:
    html = (_FIXTURES / "job_detail_ventura.html").read_text(encoding="utf-8")
    detail = extract_offer_detail(html)

    assert detail.description == (
        "Construir tuberías de datos en Python y orquestar flujos con Airflow. "
        "Python SQL Requiere asistencia presencial a la oficina dos días por semana."
    )
    assert detail.hiring_contact == (
        "Nuria Vega · Responsable de selección Iván Cordero · Talento técnico"
    )
    assert "Formación anual" not in (detail.description or "")
    assert "hace productos" not in (detail.hiring_contact or "")


def test_acerca_empleo_heading_extracts_full_description_without_other_sections() -> (
    None
):
    html = (_FIXTURES / "job_detail_acerca_empleo.html").read_text(encoding="utf-8")
    detail = extract_offer_detail(html)

    assert detail.description == (
        "Diseñar informes con SQL y Python para equipos internos. "
        "SQL Python Comunicación Modalidad híbrida: dos días por semana en oficina."
    )
    assert "Bono formación" not in (detail.description or "")
    assert "fabrica herramientas" not in (detail.description or "").lower()
    assert detail.hiring_contact is not None
    assert "Marta Ruiz" in detail.hiring_contact


def test_descripcion_heading_preferred_when_both_present() -> None:
    html = """
      <h2>Acerca del empleo</h2><p>Texto corto de respaldo.</p>
      <h2>Descripción</h2><p>Texto oficial de la descripción.</p>
      <h2>Beneficios</h2><p>Extras.</p>
    """
    detail = extract_offer_detail(html)
    assert detail.description == "Texto oficial de la descripción."
    assert "respaldo" not in (detail.description or "")


def test_heading_only_html_without_linkedin_css_classes() -> None:
    html = (_FIXTURES / "job_detail_heading.html").read_text(encoding="utf-8")
    detail = extract_offer_detail(html)

    assert "Python" in (detail.description or "")
    assert "presencial" in (detail.description or "")
    assert "Formación anual" not in (detail.description or "")
    assert detail.hiring_contact is not None
    assert "Nuria Vega" in detail.hiring_contact


@pytest.mark.parametrize(
    "html",
    [
        "",
        "<html><body><p>Sin encabezados de sección.</p></body></html>",
        "<h2>Descripción</h2><h2>Beneficios</h2><p>Teletrabajo.</p>",
    ],
)
def test_description_none_without_heading_or_body(html: str) -> None:
    assert extract_offer_detail(html).description is None


def test_hidden_elements_ignored_in_detail() -> None:
    html = """<main>
      <h2>Descripción</h2>
      <p>Python avanzado.</p>
      <span style="display: none !important">plantilla comercial</span>
      <script>ignorado</script>
      <h2>Conoce al equipo de contratación</h2>
      <p>Ana López · Talento</p>
      <p hidden>Oculto</p>
    </main>"""
    detail = extract_offer_detail(html)

    assert detail.description == "Python avanzado."
    assert detail.hiring_contact == "Ana López · Talento"


def test_sections_recognized_by_visible_heading_text_not_css() -> None:
    plain = """
      <h2>Descripción</h2>
      <p>Desarrollar APIs.</p>
      <h2>Conoce al equipo de contratación</h2>
      <p>Lucía Fernández · Responsable de selección</p>
    """
    classed = """
      <div class="show-more-less-html__markup">
        <h2 class="sr-only-only-heading">Descripción</h2>
        <p class="description__text">Desarrollar APIs.</p>
      </div>
      <section class="hiring-team-module">
        <h3 class="hiring-team-module__title">Conoce al equipo de contratación</h3>
        <div><span>Lucía Fernández</span><span>· Responsable de selección</span></div>
      </section>
    """
    plain_detail = extract_offer_detail(plain)
    classed_detail = extract_offer_detail(classed)
    assert classed_detail.description == plain_detail.description
    assert classed_detail.hiring_contact is not None
    assert "Lucía Fernández" in classed_detail.hiring_contact
    assert "Responsable de selección" in classed_detail.hiring_contact


def test_extract_is_pure_and_returns_optional_texts() -> None:
    html = (_FIXTURES / "job_detail_heading.html").read_text(encoding="utf-8")
    detail = extract_offer_detail(html)

    assert extract_offer_detail(html) == detail
    assert detail.model_config["frozen"] is True
    assert isinstance(detail, OfferDetail)
