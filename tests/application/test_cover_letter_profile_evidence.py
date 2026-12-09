from job_helper.application.cover_letter_profile_evidence import (
    certification_claims_grounded,
    education_claims_grounded,
    mastery_objects_not_in_profile,
    years_claim_supported,
)


def test_years_must_match_profile() -> None:
    profile = "## Experiencia\n\n8 años en urgencias."
    letter = "Cuento con 8 años de experiencia en enfermería."
    assert years_claim_supported(letter, profile_text=profile)
    letter_bad = "Amplia experiencia: más de 15 años en el sector."
    assert not years_claim_supported(letter_bad, profile_text=profile)


def test_education_grounded_in_profile() -> None:
    profile = "## Formación\n\nGrado en Enfermería."
    letter = "Estudié un grado en Enfermería y sigo formándome."
    assert education_claims_grounded(letter, profile_text=profile)


def test_certification_requires_profile_mention() -> None:
    profile = "## Formación\n\nRCP avanzada."
    assert certification_claims_grounded(
        "Sin certificaciones adicionales.",
        profile_text=profile,
    )
    assert not certification_claims_grounded(
        "Soy certified AWS Solutions Architect.",
        profile_text=profile,
    )


def test_mastery_objects_use_full_profile_not_offer_noise() -> None:
    profile = """
## Stack
### Dominado
- Python

## Experiencia
APIs REST en fintech.
"""
    letter = """
Estimado equipo:

Me interesa el puesto remoto. Tengo experiencia en Python y trabajo en equipo.

Atentamente.
"""
    assert mastery_objects_not_in_profile(letter, profile_text=profile) == []
