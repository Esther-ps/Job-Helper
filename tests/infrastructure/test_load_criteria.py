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
    assert search.modalities == (WorkModality.REMOTE, WorkModality.HYBRID)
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
    with pytest.raises(CriteriaLoadError) as exc_info:
        load_criteria(path)
    assert exc_info.value.code == "criteria.load.invalid"
    cause = exc_info.value.__cause__
    assert isinstance(cause, DomainError)
    assert cause.code == "criteria.rubric.sum"


@pytest.mark.parametrize(
    ("needle", "replacement", "expected_code"),
    [
        ("max_searches: 3", "max_searches: 99", "criteria.limits.max_searches"),
        (
            "max_offers_opened: 30",
            "max_offers_opened: 31",
            "criteria.limits.max_offers_opened",
        ),
        (
            "max_profiles_visited: 3",
            "max_profiles_visited: 4",
            "criteria.limits.max_profiles_visited",
        ),
    ],
)
def test_load_criteria_rejects_limits_above_hard_cap(
    tmp_path: Path, needle: str, replacement: str, expected_code: str
) -> None:
    path = tmp_path / "criteria.yaml"
    path.write_text(
        EXAMPLE.read_text(encoding="utf-8").replace(needle, replacement),
        encoding="utf-8",
    )
    with pytest.raises(CriteriaLoadError) as exc_info:
        load_criteria(path)
    assert exc_info.value.code == "criteria.load.invalid"
    cause = exc_info.value.__cause__
    assert isinstance(cause, DomainError)
    assert cause.code == expected_code


def test_load_criteria_rejects_negative_limit(tmp_path: Path) -> None:
    path = tmp_path / "criteria.yaml"
    path.write_text(
        EXAMPLE.read_text(encoding="utf-8").replace(
            "max_searches: 3", "max_searches: -1"
        ),
        encoding="utf-8",
    )
    with pytest.raises(CriteriaLoadError) as exc_info:
        load_criteria(path)
    assert exc_info.value.code == "criteria.load.invalid"
    cause = exc_info.value.__cause__
    assert isinstance(cause, DomainError)
    assert cause.code == "criteria.limits.invalid"


def test_load_criteria_transitional_yaml_with_legacy_keys(tmp_path: Path) -> None:
    raw = EXAMPLE.read_text(encoding="utf-8")
    legacy_block = (
        "  primary_modality: remote\n"
        "  modalities: [onsite]\n"
        "  modality: hybrid\n"
        '  accepted_languages: ["alemán"]\n'
    )
    raw = raw.replace(
        "  primary_modality: remote\n",
        legacy_block,
    )
    raw = raw.replace(
        "    modalities: [remote, hybrid]\n",
        "    modalities: [remote, hybrid]\n    modality: onsite\n",
    )
    path = tmp_path / "criteria.yaml"
    path.write_text(raw, encoding="utf-8")
    criteria = load_criteria(path)
    assert criteria.accepted_languages == ("español", "inglés")
    assert criteria.preferences.primary_modality is WorkModality.REMOTE
    assert criteria.searches[0].modalities == (
        WorkModality.REMOTE,
        WorkModality.HYBRID,
    )


@pytest.mark.parametrize(
    "raw",
    [
        "searches: []\npreferences: {}\n",
        "searches: backend\nlimits: {}\n",
        "preferences: [uno, dos]\nlimits: {}\n",
        "searches: []\nlimits: {}\npreferences: {}\n",
    ],
    ids=[
        "limits-absent",
        "searches-string",
        "preferences-list",
        "exclusions-rubric-absent",
    ],
)
def test_load_criteria_wraps_mapping_errors(tmp_path: Path, raw: str) -> None:
    path = tmp_path / "criteria.yaml"
    path.write_text(raw, encoding="utf-8")
    with pytest.raises(CriteriaLoadError) as exc_info:
        load_criteria(path)
    assert exc_info.value.code == "criteria.load.invalid"
    assert exc_info.value.__cause__ is not None
