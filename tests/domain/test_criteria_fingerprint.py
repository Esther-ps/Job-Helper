"""Huella de criterios que afectan a exclusiones."""

from __future__ import annotations

from tests.application.test_daily_offer_selection import _criteria

from job_helper.domain.criteria_fingerprint import exclusion_criteria_fingerprint


def test_fingerprint_changes_when_accepted_languages_change() -> None:
    base = _criteria()
    altered = base.model_copy(update={"accepted_languages": ("English",)})
    assert exclusion_criteria_fingerprint(base) != exclusion_criteria_fingerprint(
        altered
    )


def test_fingerprint_changes_when_minimum_salary_changes() -> None:
    base = _criteria()
    salary = base.preferences.salary.model_copy(
        update={"minimum": base.preferences.salary.minimum + 1}
    )
    preferences = base.preferences.model_copy(update={"salary": salary})
    altered = base.model_copy(update={"preferences": preferences})
    assert exclusion_criteria_fingerprint(base) != exclusion_criteria_fingerprint(
        altered
    )


def test_fingerprint_changes_when_preferred_locations_change() -> None:
    base = _criteria()
    preferences = base.preferences.model_copy(update={"locations": ("Barcelona",)})
    altered = base.model_copy(update={"preferences": preferences})
    assert exclusion_criteria_fingerprint(base) != exclusion_criteria_fingerprint(
        altered
    )
