from job_helper.application.profile_for_cover_letter import (
    profile_for_cover_letter_prompt,
)

_PROFILE = """## Resumen

Ada Martín, ada@example.com, busca trabajo.

## Stack

### Dominado

- Python

## Qué busco

Backend remoto.
"""


def test_profile_omits_resumen_and_redacts_contact() -> None:
    prompt = profile_for_cover_letter_prompt(_PROFILE)
    assert "Resumen" not in prompt
    assert "ada@example.com" not in prompt
    assert "Ada Martín" not in prompt
    assert "Python" in prompt
    assert "Backend remoto" in prompt
