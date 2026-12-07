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


def test_assert_payload_rejects_contact() -> None:
    try:
        assert_prompt_payload_has_no_forbidden_pii(
            {"candidate_profile": "escribe a test@example.com"},
        )
        raised = False
    except ValueError:
        raised = True
    assert raised
