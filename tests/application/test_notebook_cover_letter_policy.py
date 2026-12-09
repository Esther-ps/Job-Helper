from job_helper.application.notebook_cover_letter import (
    should_request_cover_letter_generation,
)


def test_should_not_call_groq_when_draft_exists_without_regenerate() -> None:
    assert not should_request_cover_letter_generation(
        regenerate=False,
        has_draft=True,
    )


def test_should_call_groq_on_regenerate_even_with_draft() -> None:
    assert should_request_cover_letter_generation(
        regenerate=True,
        has_draft=True,
    )
