from job_helper.domain.cv_model import parse_cv_model

_MODEL = """# Ada Martín

## Contacto

- Correo: ada.martin.ejemplo@correo.test
- Teléfono: +34 600 111 222

## Perfil

- Python.

## Experiencia

### Backend — Demo (2022 – actualidad)

- APIs REST.
"""


def test_parse_strips_name_and_contact_from_groq_body() -> None:
    parsed = parse_cv_model(_MODEL)
    assert parsed.identity.full_name == "Ada Martín"
    assert "Martin" not in parsed.body_for_prompt
    assert "Ada" not in parsed.body_for_prompt
    assert "correo.test" not in parsed.body_for_prompt
    assert "600 111" not in parsed.body_for_prompt
    assert "## Perfil" in parsed.body_for_prompt


def test_outline_has_only_section_headings() -> None:
    parsed = parse_cv_model(_MODEL)
    assert parsed.outline_for_prompt == "## Perfil\n## Experiencia"
    assert "Python" not in parsed.outline_for_prompt
    assert "Ada" not in parsed.outline_for_prompt
