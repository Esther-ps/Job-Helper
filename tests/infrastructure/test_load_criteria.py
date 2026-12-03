"""Carga de criteria.yaml."""

from __future__ import annotations

from pathlib import Path

import pytest

from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import WorkModality
from job_helper.infrastructure.storage.criteria import load_criteria
from job_helper.shared.errors import CriteriaLoadError, DomainError

ROOT = Path(__file__).resolve().parent.parent.parent
EXAMPLE = ROOT / "criteria.example.yaml"


def test_load_criteria_example_file() -> None:
    criteria = load_criteria(EXAMPLE)
    assert isinstance(criteria, Criteria)
    search = criteria.searches[0]
    assert search.modalities == (WorkModality.REMOTE,)
    assert criteria.accepted_languages == ("español", "inglés")
    assert criteria.preferences.primary_modality is WorkModality.REMOTE
    assert (
        sum(
            (
                criteria.rubric.stack_fit,
                criteria.rubric.seniority,
                criteria.rubric.modality_and_location,
                criteria.rubric.salary,
                criteria.rubric.company_trust,
                criteria.rubric.company_size,
            )
        )
        == 100
    )


def test_load_criteria_missing_file(tmp_path: Path) -> None:
    missing = tmp_path / "no-existe.yaml"
    with pytest.raises(CriteriaLoadError) as exc_info:
        load_criteria(missing)
    assert exc_info.value.code == "criteria.load.missing"


def test_load_criteria_invalid_yaml(tmp_path: Path) -> None:
    path = tmp_path / "criteria.yaml"
    path.write_text(":\n  - sin raíz válida", encoding="utf-8")
    with pytest.raises(CriteriaLoadError) as exc_info:
        load_criteria(path)
    assert exc_info.value.code == "criteria.load.invalid"


def test_load_criteria_invalid_rubric(tmp_path: Path) -> None:
    path = tmp_path / "criteria.yaml"
    path.write_text(
        EXAMPLE.read_text(encoding="utf-8").replace(
            "company_size: 10", "company_size: 9"
        ),
        encoding="utf-8",
    )
    with pytest.raises(DomainError) as exc_info:
        load_criteria(path)
    assert exc_info.value.code == "criteria.rubric.sum"


def test_load_criteria_rejects_limits_above_hard_cap(tmp_path: Path) -> None:
    path = tmp_path / "criteria.yaml"
    path.write_text(
        EXAMPLE.read_text(encoding="utf-8").replace(
            "max_searches: 3", "max_searches: 99"
        ),
        encoding="utf-8",
    )
    with pytest.raises(DomainError) as exc_info:
        load_criteria(path)
    assert exc_info.value.code == "criteria.limits.max_searches"
