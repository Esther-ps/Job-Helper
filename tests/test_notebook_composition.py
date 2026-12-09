"""API de notebook en composition."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from job_helper.application.browser_session import BrowserSessionError
from job_helper.application.daily_offer_selection import (
    RUN_RESULT_COMPLETED_EMPTY,
    RUN_RESULT_FAILED,
    DailySelectionResult,
)
from job_helper.application.notebook_environment import ComponentHealth
from job_helper.application.notebook_sandbox import NotebookSandboxBusyError
from job_helper.application.project_root import find_project_root
from job_helper.composition import (
    NotebookExecutionMode,
    _notebook_run_result,
    build_app,
    build_app_for_notebook_mode,
    reset_notebook_prueba_data,
)


def _write_job_helper_root(path: Path) -> Path:
    import shutil

    repo = Path(__file__).resolve().parents[1]
    (path / "pyproject.toml").write_text('name = "job-helper"\n', encoding="utf-8")
    shutil.copytree(
        repo / "tests/fixtures/linkedin",
        path / "tests/fixtures/linkedin",
    )
    criteria = path / "tests/fixtures/criteria-backend-madrid.yaml"
    criteria.parent.mkdir(parents=True, exist_ok=True)
    repo_criteria = (
        Path(__file__).resolve().parents[1]
        / "tests/fixtures/criteria-backend-madrid.yaml"
    )
    criteria.write_text(repo_criteria.read_text(encoding="utf-8"), encoding="utf-8")
    profile = path / "profile.example.md"
    profile.write_text("# Perfil\n\nPython\n", encoding="utf-8")
    return path


def test_build_app_habitual_uses_project_data_dir(tmp_path: Path) -> None:
    root = _write_job_helper_root(tmp_path)
    app = build_app(project_root=root)
    assert app.data_dir == (root / "data").resolve()
    assert app.criteria_path == (root / "criteria.yaml").resolve()


def test_build_app_for_notebook_prueba_uses_isolated_data(tmp_path: Path) -> None:
    root = _write_job_helper_root(tmp_path)
    app = build_app_for_notebook_mode(
        NotebookExecutionMode.PRUEBA,
        project_root=root,
    )
    assert app.offer_source_mode.value == "file"
    assert app.data_dir == (root / "data/notebook-prueba").resolve()


def test_cv_model_path_uses_example_in_prueba_mode(tmp_path: Path) -> None:
    root = _write_job_helper_root(tmp_path)
    (root / "cv.example.md").write_text("# CV ejemplo\n", encoding="utf-8")
    (root / "cv.md").write_text("# CV real\n", encoding="utf-8")
    prueba = build_app_for_notebook_mode(
        NotebookExecutionMode.PRUEBA,
        project_root=root,
    )
    habitual = build_app(project_root=root)
    assert prueba.cv_model_path() == (root / "cv.example.md").resolve()
    assert habitual.cv_model_path() == (root / "cv.md").resolve()


def test_notebook_environment_html_prueba_mode_ready() -> None:
    app = build_app_for_notebook_mode(NotebookExecutionMode.PRUEBA)
    report = app.inspect_notebook_environment()
    assert report.ready
    html_out = app.notebook_environment_html()
    assert "SQLite" in html_out


def test_run_daily_selection_notebook_prueba_mode(tmp_path: Path) -> None:
    root = _write_job_helper_root(tmp_path)
    app = build_app_for_notebook_mode(
        NotebookExecutionMode.PRUEBA,
        project_root=root,
    )
    view = app.run_daily_selection_notebook()
    assert view.error_message is None
    assert view.result is not None
    assert len(view.result.offers) <= 5
    html_out = app.notebook_selection_html(view)
    assert "jh-card" in html_out or "jh-banner" in html_out


def test_notebook_run_result_ignores_other_execution_ids(tmp_path: Path) -> None:
    log = tmp_path / "runs.jsonl"
    log.write_text(
        '{"result": "failed", "run_id": "otra-ejecucion"}\n',
        encoding="utf-8",
    )
    empty = DailySelectionResult(
        offers=(),
        empty_message="Ninguna oferta alcanza el umbral mínimo de encaje (70).",
    )
    run_result, from_log = _notebook_run_result(
        log_path=log,
        execution_id="esta-ejecucion",
        result=empty,
        execution_failed=False,
    )
    assert run_result == RUN_RESULT_COMPLETED_EMPTY
    assert from_log is False


def test_notebook_run_result_reads_log_for_matching_execution_id(
    tmp_path: Path,
) -> None:
    log = tmp_path / "runs.jsonl"
    execution_id = "ejecucion-actual"
    log.write_text(
        '{"result": "failed", "run_id": "otra"}\n'
        f'{{"result": "completed_partial", "run_id": "{execution_id}"}}\n',
        encoding="utf-8",
    )
    empty = DailySelectionResult(offers=(), empty_message="")
    run_result, from_log = _notebook_run_result(
        log_path=log,
        execution_id=execution_id,
        result=empty,
        execution_failed=False,
    )
    assert run_result == "completed_partial"
    assert from_log is True


def test_notebook_run_result_close_incomplete_prefers_failed_without_log(
    tmp_path: Path,
) -> None:
    from job_helper.domain.job_offer import JobOffer, WorkModality
    from job_helper.domain.offer_fit import (
        ExplanationFieldStatuses,
        ExplanationStatus,
        OfferFit,
        OfferScoreStatus,
    )
    from tests.uniform_dimension_scores import uniform_dimension_scores

    log = tmp_path / "runs.jsonl"
    log.write_text('{"result": "completed"}\n', encoding="utf-8")
    offer = JobOffer(
        linkedin_id="1",
        title="Dev",
        company="Acme",
        location="Madrid",
        modality=WorkModality.REMOTE,
        description="",
        salary_annual_eur=None,
        seniority="",
        contract_type="",
        sector="",
        url="https://example.com/job",
    )
    fit = OfferFit(
        offer=offer,
        score=80,
        dimension_scores=uniform_dimension_scores(stack_fit=80, seniority=80),
        explanation="",
        strengths=(),
        unmet_requirements=(),
        status=OfferScoreStatus.SEEN,
        explanation_fields=ExplanationFieldStatuses.uniform(
            ExplanationStatus.NOT_EVALUATED
        ),
    )
    result = DailySelectionResult(offers=(fit,), empty_message="")
    run_result, from_log = _notebook_run_result(
        log_path=log,
        execution_id="sin-registro",
        result=result,
        execution_failed=False,
        close_incomplete=True,
    )
    assert run_result == RUN_RESULT_FAILED
    assert from_log is False


def test_notebook_run_result_failed_without_new_log_line(tmp_path: Path) -> None:
    log = tmp_path / "runs.jsonl"
    run_result, from_log = _notebook_run_result(
        log_path=log,
        execution_id="fallida-sin-log",
        result=None,
        execution_failed=True,
    )
    assert run_result == RUN_RESULT_FAILED
    assert from_log is False


def test_habitual_environment_requires_chrome_when_unavailable() -> None:
    app = build_app_for_notebook_mode(NotebookExecutionMode.HABITUAL)
    with patch("job_helper.composition.chrome_is_available", return_value=False):
        report = app.inspect_notebook_environment()
    chrome = next(c for c in report.components if c.name == "Google Chrome")
    assert chrome.health is ComponentHealth.MISCONFIGURED
    assert report.ready is False


def test_run_daily_selection_notebook_uses_worker_thread(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = build_app_for_notebook_mode(NotebookExecutionMode.PRUEBA)
    calls: list[str] = []

    def fake_worker(fn):  # type: ignore[no-untyped-def]
        calls.append("worker")
        return fn()

    monkeypatch.setattr(
        "job_helper.composition.run_notebook_worker_task",
        fake_worker,
    )
    app.run_daily_selection_notebook()
    assert calls == ["worker"]


def test_notebook_linkedin_manual_login_chrome_missing() -> None:
    app = build_app()
    with patch("job_helper.composition.chrome_is_available", return_value=False):
        result = app.notebook_linkedin_manual_login()
    assert result.ok is False
    assert "Chrome" in result.message


def test_notebook_linkedin_manual_login_browser_session_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = build_app()

    def boom() -> None:
        raise BrowserSessionError(message="No se pudo conectar al navegador.")

    monkeypatch.setattr("job_helper.composition.chrome_is_available", lambda: True)
    monkeypatch.setattr(
        "job_helper.composition.run_notebook_worker_task",
        lambda fn: fn(),
    )
    monkeypatch.setattr(
        "job_helper.composition.ChromeSession",
        lambda **_kw: type("S", (), {"first_login": staticmethod(boom)})(),
    )
    result = app.notebook_linkedin_manual_login()
    assert result.ok is False
    assert "navegador" in result.message.lower()


def test_reset_notebook_prueba_data_raises_busy(tmp_path: Path) -> None:
    root = _write_job_helper_root(tmp_path)
    sandbox = root / "data" / "notebook-prueba"
    sandbox.mkdir(parents=True)
    from job_helper.infrastructure.storage.run_lock import FileRunLock

    lock = FileRunLock(sandbox / "run.lock")
    lock.acquire()
    try:
        with pytest.raises(NotebookSandboxBusyError):
            reset_notebook_prueba_data(project_root=root)
    finally:
        lock.release()


def test_notebook_linkedin_manual_login_opens_chrome(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _write_job_helper_root(tmp_path)
    app = build_app(project_root=root)
    opened: list[bool] = []

    class FakeSession:
        def first_login(self) -> None:
            opened.append(True)

    monkeypatch.setattr("job_helper.composition.chrome_is_available", lambda: True)
    monkeypatch.setattr(
        "job_helper.composition.ChromeSession", lambda **_kw: FakeSession()
    )

    result = app.notebook_linkedin_manual_login()
    assert opened == [True]
    assert "Chrome se cerró" in result.message


def test_notebook_linkedin_manual_login_notes_active_block(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _write_job_helper_root(tmp_path)
    data = root / "data"
    data.mkdir(parents=True, exist_ok=True)
    (data / "run-block").write_text("{}", encoding="utf-8")
    app = build_app(project_root=root)

    class FakeSession:
        def first_login(self) -> None:
            return None

    monkeypatch.setattr("job_helper.composition.chrome_is_available", lambda: True)
    monkeypatch.setattr(
        "job_helper.composition.ChromeSession", lambda **_kw: FakeSession()
    )

    result = app.notebook_linkedin_manual_login()
    assert result.execution_blocked is True
    assert "bloqueada" in result.message.lower()


def test_paths_independent_of_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _write_job_helper_root(tmp_path)
    nested = root / "notebooks"
    nested.mkdir()
    monkeypatch.chdir(nested)
    app = build_app_for_notebook_mode(
        NotebookExecutionMode.PRUEBA,
        project_root=find_project_root(start=nested),
    )
    assert app.data_dir == (root / "data/notebook-prueba").resolve()
