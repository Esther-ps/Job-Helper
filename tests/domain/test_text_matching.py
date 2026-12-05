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


def test_technology_dotnet_matches() -> None:
    assert contains_whole_phrase("Stack .NET 8 y Azure", ".NET")
    assert not contains_whole_phrase("Stack VBNET sin punto", ".NET")


def test_technology_cpp_does_not_match_isolated_c() -> None:
    assert contains_whole_phrase("Desarrollo en C++17", "C++")
    assert not contains_whole_phrase("Conocimientos de C y Python", "C++")


def test_technology_csharp_matches() -> None:
    assert contains_whole_phrase("Experiencia en C# y .NET", "C#")


def test_technology_asp_net_core_matches_across_tokenization() -> None:
    haystack = "Buscamos perfil con ASP.NET Core y SQL Server."
    assert contains_whole_phrase(haystack, "ASP.NET Core")
