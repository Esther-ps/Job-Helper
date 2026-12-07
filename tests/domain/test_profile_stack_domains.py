"""Ámbitos del stack para puntuación."""

from __future__ import annotations

from job_helper.domain.profile_stack import parse_stack_domains_for_scoring


def test_intro_map_splits_domains_by_subsection() -> None:
    profile = """## Stack

Sanidad (senior) en «Dominado». Desarrollo (junior) en «En aprendizaje».

### Dominado

- TC

### En aprendizaje

- Python
"""
    domains = parse_stack_domains_for_scoring(profile)
    assert len(domains) == 2
    assert domains[0].name == "Sanidad"
    assert domains[0].mastered == ("TC",)
    assert domains[0].learning == ()
    assert domains[1].name == "Desarrollo"
    assert domains[1].mastered == ()
    assert domains[1].learning == ("Python",)
