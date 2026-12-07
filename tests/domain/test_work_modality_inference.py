"""Inferencia conservadora de modalidad."""

from __future__ import annotations

from job_helper.domain.job_offer import WorkModality
from job_helper.domain.work_modality_inference import infer_work_modality_from_text


def test_infer_remote_from_teletrabajo_in_title() -> None:
    assert (
        infer_work_modality_from_text(
            "Ingeniero de software - 100% TELETRABAJO",
            "",
        )
        is WorkModality.REMOTE
    )


def test_unknown_without_explicit_markers() -> None:
    assert (
        infer_work_modality_from_text("Backend developer", "") is WorkModality.UNKNOWN
    )
