"""Parser de tecnologías en la sección Stack del perfil."""

from __future__ import annotations

from job_helper.domain.profile_stack import parse_stack_technologies


def test_parse_stack_technologies_reads_dominado_and_learning() -> None:
    profile = """## Stack

### Dominado

Python y PostgreSQL.

### En aprendizaje

Go
"""
    stack = parse_stack_technologies(profile)
    assert stack.mastered == ("Python", "PostgreSQL")
    assert stack.learning == ("Go",)


def test_parse_stack_without_section_returns_empty() -> None:
    profile = "## Resumen\n\nSolo texto suelto con Python."
    stack = parse_stack_technologies(profile)
    assert stack.mastered == ()
    assert stack.learning == ()


def test_parse_stack_strips_markdown_bullets() -> None:
    profile = """## Stack

### Dominado

- Python
* PostgreSQL

### En aprendizaje

• Go
"""
    stack = parse_stack_technologies(profile)
    assert stack.mastered == ("Python", "PostgreSQL")
    assert stack.learning == ("Go",)
