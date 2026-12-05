"""Composición build_app con fixtures locales."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from job_helper.composition import OfferSourceMode, build_app
from job_helper.infrastructure.ai.null_offer_memory import NullOfferMemory


def test_build_app_file_mode_runs_daily_selection(tmp_path: Path) -> None:
    profile = tmp_path / "profile.md"
    profile.write_text(
        "## Stack\n\n### Dominado\n\nPython\n\n## Experiencia\n\nmid remoto\n",
        encoding="utf-8",
    )
    criteria = tmp_path / "criteria.yaml"
    criteria.write_text(
        (
            Path(__file__).resolve().parents[0]
            / "fixtures"
            / "criteria-backend-madrid.yaml"
        ).read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    data_dir = tmp_path / "data"
    fixtures = Path(__file__).resolve().parents[0] / "fixtures" / "linkedin"

    app = build_app(
        criteria_path=criteria,
        profile_path=profile,
        data_dir=data_dir,
        offer_source_mode=OfferSourceMode.FILE,
        fixtures_root=fixtures,
    )
    with patch(
        "job_helper.composition.open_offer_memory",
        return_value=NullOfferMemory(),
    ):
        result = app.run_daily_selection()
    report = app.format_selection(result)

    assert isinstance(result.offers, tuple)
    assert len(result.offers) <= 5
    if result.has_offers:
        assert "Backend Developer" in report or "Python Engineer" in report
    else:
        assert result.empty_message
