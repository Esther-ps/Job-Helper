from job_helper.application.cover_letter_validator import validate_cover_letter_markdown

_SAMPLE = """**Asunto: Candidatura para el puesto de Backend Developer**

Estimado equipo de selección de Acme:

Me gustaría presentar mi candidatura al puesto de Backend Developer.

Muchas gracias por su tiempo.

Atentamente.
"""


def test_validate_accepts_well_formed_letter() -> None:
    ok, reason = validate_cover_letter_markdown(_SAMPLE)
    assert ok
    assert reason == ""


def test_validate_rejects_contact_data() -> None:
    bad = _SAMPLE + "\n\nContacto: candidato@example.com"
    ok, reason = validate_cover_letter_markdown(bad)
    assert not ok
    assert "contacto" in reason.lower()


def test_validate_rejects_template_markers() -> None:
    bad = _SAMPLE.replace("Backend", "{{puesto}}")
    ok, _reason = validate_cover_letter_markdown(bad)
    assert not ok


def test_validate_rejects_internal_references() -> None:
    bad = _SAMPLE + "\n\nPuntuación total: 88 / 100"
    ok, _reason = validate_cover_letter_markdown(bad)
    assert not ok


_ENGLISH = """**Subject: Application for Backend Developer**

Dear hiring team at Acme:

I would like to apply for the Backend Developer role.

Sincerely.
"""


def test_validate_accepts_english_structure() -> None:
    ok, reason = validate_cover_letter_markdown(_ENGLISH, output_language="inglés")
    assert ok, reason
    assert reason == ""
