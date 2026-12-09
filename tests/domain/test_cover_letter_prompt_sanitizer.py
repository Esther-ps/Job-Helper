from job_helper.domain.cover_letter_prompt_sanitizer import (
    assert_prompt_payload_has_no_forbidden_pii,
    sanitize_text_for_cover_letter_prompt,
)


def test_sanitize_redacts_dni_email_and_personal_url() -> None:
    text = "Contacto: ada@example.com DNI 12345678Z https://linkedin.com/in/ada-martin"
    out = sanitize_text_for_cover_letter_prompt(text)
    assert "ada@example.com" not in out
    assert "12345678Z" not in out
    assert "linkedin.com/in" not in out


def test_sanitize_redacts_intro_name() -> None:
    text = "Soy Esther Patiño y busco backend."
    out = sanitize_text_for_cover_letter_prompt(text)
    assert "Esther" not in out
    assert "Patiño" not in out


def test_sanitize_keeps_tech_and_role_terms() -> None:
    text = (
        "## Stack\n\n- Machine Learning\n\n"
        "## Experiencia\n\n**Backend Developer:** APIs con Python."
    )
    out = sanitize_text_for_cover_letter_prompt(text)
    assert "Machine Learning" in out
    assert "Backend Developer" in out
    assert "Python" in out


def test_sanitize_redacts_dni_with_spaces_and_address_line() -> None:
    text = "Calle Mayor 12, 28013 Madrid\nDNI 12 345 678 Z"
    out = sanitize_text_for_cover_letter_prompt(text)
    assert "28013" not in out
    assert "345 678" not in out


def test_output_pii_detects_dni_in_letter() -> None:
    from job_helper.domain.cover_letter_prompt_sanitizer import (
        cover_letter_output_has_forbidden_pii,
    )

    assert cover_letter_output_has_forbidden_pii("Mi DNI es 12345678Z.")


def test_assert_payload_rejects_contact() -> None:
    try:
        assert_prompt_payload_has_no_forbidden_pii(
            {"candidate_profile": "escribe a test@example.com"},
        )
        raised = False
    except ValueError:
        raised = True
    assert raised
