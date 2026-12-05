"""Composición build_app con fixtures locales."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from job_helper.application.run_brake import RunBlockedError
from job_helper.composition import OfferSourceMode, build_app
from job_helper.infrastructure.browser.chrome_session import ChromeSession


def _fixture_profile(tmp_path: Path) -> Path:
    profile = tmp_path / "profile.md"
    profile.write_text(
        "## Stack\n\n### Dominado\n\nPython\n\n## Experiencia\n\nmid remoto\n",
        encoding="utf-8",
    )
    return profile


def _fixture_criteria(tmp_path: Path) -> Path:
    criteria = tmp_path / "criteria.yaml"
    criteria.write_text(
        (
            Path(__file__).resolve().parents[0]
            / "fixtures"
            / "criteria-backend-madrid.yaml"
        ).read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    return criteria


def test_build_app_file_mode_runs_without_external_ai(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    fixtures = Path(__file__).resolve().parents[0] / "fixtures" / "linkedin"

    app = build_app(
        criteria_path=_fixture_criteria(tmp_path),
        profile_path=_fixture_profile(tmp_path),
        data_dir=data_dir,
        offer_source_mode=OfferSourceMode.FILE,
        fixtures_root=fixtures,
    )
    with (
        patch("job_helper.composition.open_offer_memory") as open_memory,
        patch("job_helper.composition.open_fit_explainer") as open_groq,
    ):
        result = app.run_daily_selection()
        open_memory.assert_not_called()
        open_groq.assert_not_called()
    report = app.format_selection(result)

    assert isinstance(result.offers, tuple)
    assert len(result.offers) <= 5
    if result.has_offers:
        assert "Backend Developer" in report or "Python Engineer" in report
    else:
        assert result.empty_message


def test_linkedin_mode_checks_block_before_chrome(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True)
    block_path = data_dir / "run-block"
    block_path.write_text(
        json.dumps({"signal": "captcha", "blocked_at": "2026-12-05T00:00:00+00:00"}),
        encoding="utf-8",
    )

    app = build_app(
        criteria_path=_fixture_criteria(tmp_path),
        profile_path=_fixture_profile(tmp_path),
        data_dir=data_dir,
        offer_source_mode=OfferSourceMode.LINKEDIN,
    )
    with (
        patch("job_helper.composition.open_offer_memory") as open_memory,
        patch("job_helper.composition.open_fit_explainer") as open_groq,
        patch.object(ChromeSession, "start") as chrome_start,
    ):
        with pytest.raises(RunBlockedError):
            app.run_daily_selection()
        chrome_start.assert_not_called()
        open_memory.assert_not_called()
        open_groq.assert_not_called()


def test_preparation_failure_writes_failed_run_log(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    missing_criteria = tmp_path / "no-criteria.yaml"
    app = build_app(
        criteria_path=missing_criteria,
        profile_path=_fixture_profile(tmp_path),
        data_dir=data_dir,
        offer_source_mode=OfferSourceMode.FILE,
    )
    with pytest.raises(Exception):
        app.run_daily_selection()
    log_path = data_dir / "runs.jsonl"
    assert log_path.is_file()
    line = log_path.read_text(encoding="utf-8").strip()
    payload = json.loads(line)
    assert payload["result"] == "failed"
