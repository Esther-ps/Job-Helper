"""El parser ignora ejemplos en backticks y prosa instructiva."""

from __future__ import annotations

from job_helper.domain.profile_seniority import parse_domain_seniority_levels
from job_helper.domain.profile_stack import parse_stack_domains_for_scoring


def test_inline_code_examples_do_not_create_domains_or_levels() -> None:
    profile = """## Experiencia

**Backend (mid):** APIs HTTP.

## Stack

Si mezclas ámbitos, usa (`Sanidad (senior) en «Dominado».`
`Desarrollo (junior) en «En aprendizaje».`)

### Dominado

- Python

### En aprendizaje

- Go
"""
    domains = parse_stack_domains_for_scoring(profile)
    levels = parse_domain_seniority_levels(profile)
    assert len(domains) == 1
    assert domains[0].name == ""
    assert domains[0].mastered == ("Python",)
    assert levels == {"backend": "mid"}
