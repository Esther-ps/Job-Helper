"""Parser de listados y fichas de LinkedIn en vivo."""

from __future__ import annotations

from job_helper.infrastructure.browser.linkedin_live_parse import (
    extract_live_job_description,
    parse_live_search_cards,
    parse_search_cards_merged,
)


def test_parse_live_search_cards_from_job_view_urls() -> None:
    html = """
    <html><body>
    <a href="https://www.linkedin.com/jobs/view/111">One</a>
    <a href="https://www.linkedin.com/jobs/view/222">Two</a>
    </body></html>
  """
    parsed = parse_live_search_cards(html)
    assert parsed.status == "cards"
    assert [card.linkedin_id for card in parsed.cards] == ["111", "222"]


def test_parse_search_cards_merged_prefers_fixture() -> None:
    fixture = """
    <div data-linkedin-id="4321" data-title="Backend" data-company="Acme"
         data-location="Madrid" data-modality="remote"
         data-url="https://www.linkedin.com/jobs/view/4321"></div>
    <a href="https://www.linkedin.com/jobs/view/9999">other</a>
  """
    parsed = parse_search_cards_merged(fixture)
    assert [card.linkedin_id for card in parsed.cards] == ["4321"]


def test_extract_live_job_description_from_markup_class() -> None:
    html = """
    <div class="jobs-description__content">
      <p>Desarrollo backend con Python.</p>
    </div>
    """
    text = extract_live_job_description(html)
    assert "Python" in text


def test_extract_live_job_description_from_nested_markup() -> None:
    from pathlib import Path

    html = (
        Path(__file__).resolve().parents[1]
        / "fixtures"
        / "linkedin"
        / "live-detail"
        / "nested-description.html"
    ).read_text(encoding="utf-8")
    text = extract_live_job_description(html)
    assert "Python" in text
    assert "APIs REST" in text


def test_extract_live_job_description_from_embedded_voyager_json() -> None:
    from pathlib import Path

    html = (
        Path(__file__).resolve().parents[1]
        / "fixtures"
        / "linkedin"
        / "live-detail"
        / "voyager-json-embedded.html"
    ).read_text(encoding="utf-8")
    text = extract_live_job_description(html)
    assert "Python" in text


def test_extract_live_job_description_from_json_ld() -> None:
    from pathlib import Path

    html = (
        Path(__file__).resolve().parents[1]
        / "fixtures"
        / "linkedin"
        / "live-detail"
        / "json-ld-description.html"
    ).read_text(encoding="utf-8")
    text = extract_live_job_description(html)
    assert "Python" in text
    assert "SQL" in text


def test_extract_live_job_description_decodes_unicode_json() -> None:
    html = r'{"description":{"text":"Trabajo con caf\u00e9 y APIs."}}'
    text = extract_live_job_description(html)
    assert "café" in text


def test_extract_live_job_description_from_show_more_markup_motion_div() -> None:
    html = """
    <motion.div class="show-more-less-html__markup">
      <p>Buscamos perfil con Python, SQL y visualización de datos.</p>
    </motion.div>
    """
    text = extract_live_job_description(html)
    assert "Python" in text


def test_search_browse_step_delay_is_about_thirty_seconds() -> None:
    from job_helper.domain.human_pacer import search_browse_step_delay

    sample = [search_browse_step_delay() for _ in range(20)]
    assert all(27.0 <= value <= 33.0 for value in sample)
