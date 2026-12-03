"""Plantillas locales de perfil y criterios en la raíz del repositorio."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PROFILE_EXAMPLE = ROOT / "profile.example.md"
CRITERIA_EXAMPLE = ROOT / "criteria.example.yaml"

TRUST_SIGNALS = [
    "verified_page",
    "employee_count",
    "company_age",
    "recruitment_agency_or_consultancy",
    "repost",
]

PROFILE_HEADERS = [
    "Resumen",
    "Experiencia",
    "Stack",
    "Dominado",
    "En aprendizaje",
    "Idiomas",
    "Qué busco",
    "Qué no quiero",
    "Ejemplos de ofertas ideales",
    "Ejemplos de ofertas que descartaría",
]

PROFILE_BODY_PHRASES = [
    "Ada Martín es una desarrolladora backend de ejemplo y busca trabajo remoto.",
    "Tres años en Ejemplo Software S.L. manteniendo APIs HTTP.",
    "Python y PostgreSQL.",
    "Go.",
    "Español nativo e inglés B2.",
    "Un puesto de backend, remoto, en un equipo de producto.",
    "Guardias, presencial a diario y prácticas.",
    "Backend Python remoto, con salario publicado y empresa con página verificada.",
    "Prácticas presenciales sin salario publicadas por una agencia.",
]

CRITERIA_LITERAL_PHRASES = [
    "Una coincidencia descarta la oferta antes de llegar al modelo.",
    "Si la oferta no publica salario, ese criterio no penaliza.",
    "página verificada",
    "número de empleados",
    "antigüedad de la empresa",
    "agencia de selección o consultora",
    "republicación",
    "euros al año",
]

_KEY_LINE = re.compile(r"^(\s*)([a-z][a-z0-9_]*):\s*")


def _markdown_headers(text: str) -> list[str]:
    headers: list[str] = []
    for line in text.splitlines():
        match = re.match(r"^#{2,3}\s+(.+?)\s*$", line)
        if match:
            headers.append(match.group(1))
    return headers


def _git_check_ignore(relative_path: str) -> int:
    return subprocess.run(
        ["git", "check-ignore", "-q", relative_path],
        cwd=ROOT,
        check=False,
    ).returncode


def _lines_before_snake_case_keys_have_comments(text: str) -> None:
    lines = text.splitlines()
    for index, line in enumerate(lines):
        match = _KEY_LINE.match(line)
        if not match:
            continue
        if index == 0:
            raise AssertionError(f"Clave sin comentario previo: {line}")
        previous = lines[index - 1].strip()
        if not previous.startswith("#"):
            raise AssertionError(
                f"La línea anterior a «{line.strip()}» no es comentario: «{previous}»"
            )


def test_profile_example_has_all_sections() -> None:
    text = PROFILE_EXAMPLE.read_text(encoding="utf-8")
    assert _markdown_headers(text) == PROFILE_HEADERS
    for phrase in PROFILE_BODY_PHRASES:
        assert phrase in text


def test_criteria_example_matches_contract() -> None:
    raw = CRITERIA_EXAMPLE.read_text(encoding="utf-8")
    for phrase in CRITERIA_LITERAL_PHRASES:
        assert phrase in raw
    _lines_before_snake_case_keys_have_comments(raw)

    data = yaml.safe_load(raw)
    search = data["searches"][0]
    assert search["modalities"] == ["remote"]
    assert search["posted_within"] == "f_TPR=r86400"

    limits = data["limits"]
    assert limits["max_searches"] == 3
    assert limits["max_offers_opened"] == 30
    assert limits["max_profiles_visited"] == 3
    assert limits["fit_threshold"] == 70

    rubric = data["rubric"]
    assert rubric == {
        "stack_fit": 30,
        "seniority": 15,
        "modality_and_location": 15,
        "salary": 15,
        "company_trust": 15,
        "company_size": 10,
    }
    assert sum(rubric.values()) == 100

    exclusions = data["exclusions"]
    for key in (
        "title_words",
        "description_words",
        "technologies",
        "required_languages",
        "seniority",
        "companies",
        "sectors",
        "contract_types",
    ):
        assert exclusions[key], f"La lista de exclusión «{key}» está vacía"

    preferences = data["preferences"]
    assert preferences["modalities"] == ["remote"]
    assert preferences["accepted_languages"] == ["español", "inglés"]
    assert preferences["company_trust_signals"] == TRUST_SIGNALS
    assert data["rules"]["company_trust_signals"] == TRUST_SIGNALS
    assert data["rules"]["missing_salary_does_not_penalize"] is True


def test_real_profile_and_criteria_are_ignored() -> None:
    assert _git_check_ignore("profile.md") == 0
    assert _git_check_ignore("criteria.yaml") == 0


def test_example_templates_are_not_ignored() -> None:
    assert _git_check_ignore("profile.example.md") == 1
    assert _git_check_ignore("criteria.example.yaml") == 1
