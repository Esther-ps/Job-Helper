"""Política del notebook para el lote de documentos de candidatura."""

from __future__ import annotations

import shutil
from pathlib import Path

from tests.uniform_dimension_scores import uniform_dimension_scores

from job_helper.application.daily_offer_selection import DailySelectionResult
from job_helper.application.notebook_offer_documents import (
    any_offer_document_on_disk,
    groq_ready_for_offer_documents,
    offer_document_batch_blocked_reason,
)
from job_helper.application.offer_document_export import default_cover_letter_path
from job_helper.composition import (
    NotebookExecutionMode,
    NotebookExecutionView,
    build_app_for_notebook_mode,
)
from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.domain.offer_fit import (
    ExplanationFieldStatuses,
    ExplanationStatus,
    OfferFit,
    OfferScoreStatus,
)

_REPO = Path(__file__).resolve().parents[2]


def _write_job_helper_root(tmp_path: Path) -> Path:
    (tmp_path / "pyproject.toml").write_text('name = "job-helper"\n', encoding="utf-8")
    shutil.copytree(
        _REPO / "tests/fixtures/linkedin",
        tmp_path / "tests/fixtures/linkedin",
    )
    criteria = tmp_path / "tests/fixtures/criteria-backend-madrid.yaml"
    criteria.parent.mkdir(parents=True, exist_ok=True)
    criteria.write_text(
        (_REPO / "tests/fixtures/criteria-backend-madrid.yaml").read_text(
            encoding="utf-8"
        ),
        encoding="utf-8",
    )
    (tmp_path / "profile.example.md").write_text(
        "# Perfil\n\n## Stack\n\n- Python\n",
        encoding="utf-8",
    )
    return tmp_path


def _fit(linkedin_id: str, score: int) -> OfferFit:
    offer = JobOffer(
        linkedin_id=linkedin_id,
        title="Backend Developer",
        company="Acme",
        location="Madrid",
        modality=WorkModality.REMOTE,
        description="Python.",
        salary_annual_eur=None,
        seniority="mid",
        contract_type="indefinido",
        sector="software",
        url=f"https://example.test/job/{linkedin_id}",
    )
    return OfferFit(
        offer=offer,
        score=score,
        dimension_scores=uniform_dimension_scores(stack_fit=score, seniority=score),
        explanation="",
        strengths=(),
        unmet_requirements=(),
        status=OfferScoreStatus.SEEN,
        explanation_fields=ExplanationFieldStatuses.uniform(
            ExplanationStatus.NOT_EVALUATED,
        ),
    )


def _view_with_scores(*scores: tuple[str, int]) -> NotebookExecutionView:
    offers = tuple(_fit(linkedin_id, score) for linkedin_id, score in scores)
    return NotebookExecutionView(
        result=DailySelectionResult(offers=offers, empty_message=""),
        run_result=None,
        error_message=None,
        partial=False,
        run_result_from_current_execution=False,
    )


def test_no_generation_when_groq_unavailable() -> None:
    app = build_app_for_notebook_mode(
        NotebookExecutionMode.PRUEBA,
        prueba_groq_enabled=False,
    )
    assert not groq_ready_for_offer_documents(app)
    blocked = offer_document_batch_blocked_reason(app)
    assert blocked is not None
    assert "Groq" in blocked
    assert "desactivado" in blocked.lower()


def test_offer_document_batch_only_includes_at_or_above_threshold(
    tmp_path: Path,
) -> None:
    root = _write_job_helper_root(tmp_path)
    app = build_app_for_notebook_mode(
        NotebookExecutionMode.PRUEBA,
        project_root=root,
    )
    # El fixture de criterios usa fit_threshold 50.
    view = _view_with_scores(("bajo", 49), ("alto", 85))
    qualifying = app.list_offer_document_fits(view)
    assert [fit.offer.linkedin_id for fit in qualifying] == ["alto"]


def test_groq_ready_when_at_least_one_generator_available() -> None:
    class _StubApp:
        def open_cover_letter_generator(self):
            return object()

        def open_adapted_cv_generator(self):
            return None

    class _StubNoGroq:
        def open_cover_letter_generator(self):
            return None

        def open_adapted_cv_generator(self):
            return None

    assert groq_ready_for_offer_documents(_StubApp())  # type: ignore[arg-type]
    assert not groq_ready_for_offer_documents(_StubNoGroq())  # type: ignore[arg-type]


def test_any_offer_document_on_disk_isolated_by_data_dir(tmp_path: Path) -> None:
    fits = (_fit("iso-1", 80),)
    habitual = tmp_path / "data"
    prueba = tmp_path / "notebook-prueba"
    letter = default_cover_letter_path(habitual, "iso-1")
    letter.parent.mkdir(parents=True)
    letter.write_text("carta", encoding="utf-8")

    assert any_offer_document_on_disk(habitual, fits)
    assert not any_offer_document_on_disk(prueba, fits)
