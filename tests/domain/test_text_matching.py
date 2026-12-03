"""Comparación de texto del dominio."""

from job_helper.domain.text_matching import contains_whole_phrase, normalize_text


def test_normalize_text_strips_accents_and_case() -> None:
    assert normalize_text("Prácticas") == normalize_text("practicas")


def test_whole_word_does_not_match_inside_another_word() -> None:
    assert not contains_whole_phrase("microcobolista", "cobol")


def test_whole_word_matches_with_accents_and_case() -> None:
    assert contains_whole_phrase("Oferta de PRÁCTICAS remuneradas", "practicas")


def test_whole_phrase_across_spaces() -> None:
    assert contains_whole_phrase("Sector: juego de azar online", "juego de azar")
