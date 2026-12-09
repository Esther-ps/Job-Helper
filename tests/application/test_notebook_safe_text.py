from job_helper.application.notebook_safe_text import (
    safe_notebook_html_paragraph,
    safe_notebook_message,
)


def test_safe_notebook_message_strips_tags_and_escapes() -> None:
    assert safe_notebook_message("<img src=x onerror=alert(1)>hola") == "hola"


def test_safe_html_paragraph_escapes_content() -> None:
    html_out = safe_notebook_html_paragraph("<b>ok</b>", error=True)
    assert "<b>" not in html_out
    assert "ok</p>" in html_out
