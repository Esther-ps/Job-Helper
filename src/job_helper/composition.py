"""Raíz de composición: adaptadores concretos y caso de uso de selección diaria."""

from __future__ import annotations

import os
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from job_helper.application.adapted_cv_generator import AdaptedCvGenerator
from job_helper.application.adapted_cv_service import (
    resolve_cv_photo_path,
    resolve_cv_photo_reference,
)
from job_helper.application.browser_session import BrowserSessionError
from job_helper.application.cover_letter_generator import CoverLetterGenerator
from job_helper.application.cover_letter_service import load_cover_letter_template
from job_helper.application.cv_pdf_renderer import CvPdfRenderer
from job_helper.application.daily_offer_selection import (
    RUN_RESULT_COMPLETED,
    RUN_RESULT_COMPLETED_EMPTY,
    RUN_RESULT_FAILED,
    DailySelectionIncompleteError,
    DailySelectionResult,
    DailySelectionRun,
    format_daily_selection_report,
    run_daily_offer_selection,
)
from job_helper.application.daily_selection_recovery import (
    historical_offers_for_display,
    load_recovery_snapshot,
    recover_selection_from_store,
)
from job_helper.application.fit_explainer import FitExplainer
from job_helper.application.notebook_environment import (
    ComponentHealth,
    ComponentStatus,
    EnvironmentReport,
)
from job_helper.application.notebook_errors import user_message_for_exception
from job_helper.application.notebook_execution import run_notebook_worker_task
from job_helper.application.notebook_linkedin import NotebookLinkedInManualResult
from job_helper.application.notebook_presenter import (
    build_selection_summary,
    render_environment_html,
    render_error_html,
    render_info_html,
    render_loading_html,
    render_selection_html,
)
from job_helper.application.notebook_run_log import (
    new_notebook_execution_id,
    read_run_result_for_id,
)
from job_helper.application.notebook_sandbox import (
    NotebookSandboxBusyError,
    clear_notebook_sandbox_directory,
    is_notebook_prueba_data_dir,
    notebook_test_data_dir,
    validate_notebook_sandbox_target,
)
from job_helper.application.offer_documents import (
    DocumentWriteResult,
    generate_offer_documents,
)
from job_helper.application.offer_memory import OfferMemory
from job_helper.application.offer_score_store import OfferScoreStore
from job_helper.application.project_root import find_project_root, resolve_project_path
from job_helper.application.run_brake import (
    RiskDetectedError,
    RunBrake,
    RunPersistenceError,
    build_run_brake,
    ensure_run_not_blocked,
)
from job_helper.application.run_lock import RunLockError
from job_helper.domain.criteria import Criteria
from job_helper.domain.offer_fit import OfferFit
from job_helper.infrastructure.ai.groq_adapted_cv import open_adapted_cv_generator
from job_helper.infrastructure.ai.groq_cover_letter import open_cover_letter_generator
from job_helper.infrastructure.ai.groq_fit_model import open_fit_explainer
from job_helper.infrastructure.ai.mem0_offer_memory import open_offer_memory
from job_helper.infrastructure.ai.null_offer_memory import NullOfferMemory
from job_helper.infrastructure.browser.chrome_session import (
    ChromeSession,
    chrome_is_available,
)
from job_helper.infrastructure.browser.linkedin_offer_source import (
    build_linkedin_offer_source,
)
from job_helper.infrastructure.storage.criteria import load_criteria
from job_helper.infrastructure.storage.cv_model import load_cv_model
from job_helper.infrastructure.storage.file_offer_source import build_file_offer_source
from job_helper.infrastructure.storage.offer_score_sqlite import SqliteOfferScoreStore
from job_helper.infrastructure.storage.profile import load_profile
from job_helper.infrastructure.storage.reportlab_cv_pdf import ReportLabCvPdfRenderer
from job_helper.infrastructure.storage.run_block import FileRunBlocker
from job_helper.infrastructure.storage.run_lock import FileRunLock
from job_helper.infrastructure.storage.run_log import JsonRunLog
from job_helper.shared.errors import CriteriaLoadError, ProfileLoadError


class OfferSourceMode(StrEnum):
    FILE = "file"
    LINKEDIN = "linkedin"


class NotebookExecutionMode(StrEnum):
    """Modo de ejecución expuesto en el notebook."""

    PRUEBA = "prueba"
    HABITUAL = "habitual"


NOTEBOOK_TEST_DATA_REL = Path("data/notebook-prueba")
NOTEBOOK_TEST_FIXTURES_REL = Path("tests/fixtures/linkedin")
NOTEBOOK_TEST_CRITERIA_REL = Path("tests/fixtures/criteria-backend-madrid.yaml")
NOTEBOOK_TEST_PROFILE_REL = Path("profile.example.md")
COVER_LETTER_TEMPLATE_REL = Path("templates/cover_letter.md")
CV_EXAMPLE_REL = Path("cv.example.md")
CV_REL = Path("cv.md")


@dataclass(frozen=True, slots=True)
class NotebookExecutionView:
    """Resultado de una ejecución iniciada desde Jupyter."""

    result: DailySelectionResult | None
    run_result: str | None
    error_message: str | None
    partial: bool
    run_result_from_current_execution: bool
    recovered_from_history: bool = False
    historical_offers: tuple[OfferFit, ...] = ()


@dataclass(slots=True)
class JobHelperApp:
    """Punto de entrada: carga datos locales y ejecuta la selección diaria."""

    project_root: Path
    criteria_path: Path
    profile_path: Path
    data_dir: Path
    offer_source_mode: OfferSourceMode
    fixtures_root: Path | None = None
    prueba_groq_enabled: bool = False

    def load_criteria(self) -> Criteria:
        return load_criteria(self.criteria_path)

    def load_profile_text(self) -> str:
        return load_profile(self.profile_path)

    def run_daily_selection(
        self, *, notebook_run_id: str | None = None
    ) -> DailySelectionResult:
        blocker = FileRunBlocker(self.data_dir / "run-block")
        log_writer = JsonRunLog(self.data_dir / "runs.jsonl")
        brake = build_run_brake(blocker, log_writer, run_id=notebook_run_id)
        run_lock = FileRunLock(self.data_dir / "run.lock")
        criteria: Criteria | None = None
        score_store: OfferScoreStore | None = None
        lock_held = False
        try:
            run_lock.acquire()
            lock_held = True
            criteria = self.load_criteria()
            profile_text = self.load_profile_text()
            score_store = self._score_store()
            recovery_path = self.data_dir / "daily-selection-recovery.json"

            if self.offer_source_mode is OfferSourceMode.FILE:
                return self._run_file_mode(
                    criteria=criteria,
                    profile_text=profile_text,
                    score_store=score_store,
                    brake=brake,
                    recovery_path=recovery_path,
                )

            ensure_run_not_blocked(blocker)
            offer_memory = self._offer_memory()
            fit_explainer = open_fit_explainer()
            session = ChromeSession(
                profile_dir=self.project_root / ".job-helper/chrome-profile",
                port_file=self.data_dir / "chrome-port",
            )
            run_outcome: DailySelectionRun | None = None
            run_error: BaseException | None = None
            try:
                session.start()
                session.connect()
                source = build_linkedin_offer_source(
                    new_page=session.new_page,
                    brake=brake,
                    data_dir=self.data_dir,
                )
                outcome = run_daily_offer_selection(
                    criteria=criteria,
                    profile_text=profile_text,
                    source=source,
                    score_store=score_store,
                    offer_memory=offer_memory,
                    brake=brake,
                    fit_explainer=fit_explainer,
                    finalize_run=False,
                    recovery_path=recovery_path,
                )
                assert isinstance(outcome, DailySelectionRun)
                run_outcome = outcome
            except Exception as exc:
                run_error = exc
                raise
            finally:
                close_error: BaseException | None = None
                finish_error: BaseException | None = None
                try:
                    session.close()
                except Exception as exc:
                    close_error = exc
                if run_outcome is not None and brake.is_run_active():
                    logged_result = (
                        RUN_RESULT_FAILED
                        if close_error is not None
                        else run_outcome.run_result
                    )
                    try:
                        _try_finish_run(brake, result=logged_result)
                    except RunPersistenceError as exc:
                        finish_error = exc
                elif (
                    run_error is not None
                    and not isinstance(run_error, RiskDetectedError)
                    and brake.is_run_active()
                ):
                    try:
                        _try_finish_run(brake, result=RUN_RESULT_FAILED)
                    except RunPersistenceError as exc:
                        finish_error = exc
                post_error = run_error or close_error or finish_error
                if run_outcome is not None and post_error is not None:
                    raise DailySelectionIncompleteError(
                        selection=run_outcome.selection,
                        message=(
                            "La selección diaria se calculó, pero la ejecución "
                            "no pudo cerrarse por completo."
                        ),
                        cause=post_error,
                    )
                if run_error is not None:
                    if close_error is not None:
                        raise run_error from close_error
                    raise run_error
                if close_error is not None:
                    raise close_error
                if finish_error is not None:
                    raise finish_error
            assert run_outcome is not None
            return run_outcome.selection
        except RunLockError:
            raise
        except Exception:
            brake.record_preparation_failure(
                limits=criteria.limits if criteria is not None else None,
            )
            raise
        finally:
            if lock_held:
                run_lock.release()

    def _historical_shortlist_for_display(
        self,
        result: DailySelectionResult,
    ) -> tuple[DailySelectionResult, tuple, bool]:
        """Shortlist actual intacta; historial del snapshot aparte (sin métricas)."""
        history = self._notebook_historical_offers(result)
        return result, history, bool(history)

    def _notebook_historical_offers(
        self,
        result: DailySelectionResult,
    ) -> tuple:
        score_store = self._score_store()
        snapshot = score_store.load_recovery_snapshot()
        if snapshot is None:
            snapshot = load_recovery_snapshot(
                self.data_dir / "daily-selection-recovery.json",
            )
        if snapshot is None or not snapshot.offers:
            return ()
        exclude = frozenset(fit.offer.linkedin_id for fit in result.offers)
        return historical_offers_for_display(
            score_store,
            snapshot=snapshot,
            exclude_linkedin_ids=exclude,
        )

    def load_recovered_selection(self) -> DailySelectionResult | None:
        score_store = self._score_store()
        snapshot = score_store.load_recovery_snapshot()
        if snapshot is None:
            snapshot = load_recovery_snapshot(
                self.data_dir / "daily-selection-recovery.json"
            )
        if snapshot is None:
            return None
        criteria = self.load_criteria()
        recovered = recover_selection_from_store(
            score_store,
            snapshot=snapshot,
            criteria=criteria,
        )
        if recovered is None:
            return None
        return DailySelectionResult(
            offers=recovered.offers,
            empty_message=recovered.empty_message,
        )

    def _run_file_mode(
        self,
        *,
        criteria: Criteria,
        profile_text: str,
        score_store: OfferScoreStore,
        brake: RunBrake,
        recovery_path: Path,
    ) -> DailySelectionResult:
        """Modo fichero: sin red; Mem0 nulo; Groq solo si ``prueba_groq_enabled``."""
        root = self.fixtures_root or resolve_project_path(
            NOTEBOOK_TEST_FIXTURES_REL,
            project_root=self.project_root,
        )
        source = build_file_offer_source(root)
        offer_memory: OfferMemory = NullOfferMemory()
        fit_explainer: FitExplainer | None = (
            open_fit_explainer() if self._groq_allowed_for_run() else None
        )
        return run_daily_offer_selection(
            criteria=criteria,
            profile_text=profile_text,
            source=source,
            score_store=score_store,
            offer_memory=offer_memory,
            brake=brake,
            fit_explainer=fit_explainer,
            recovery_path=recovery_path,
        )

    def format_selection(self, result: DailySelectionResult) -> str:
        return format_daily_selection_report(result)

    def inspect_notebook_environment(self) -> EnvironmentReport:
        """Comprueba perfil, criterios, SQLite y componentes opcionales."""
        components: list[ComponentStatus] = []
        messages: list[str] = []

        components.append(self._check_profile_component())
        components.append(self._check_criteria_component())
        components.append(self._check_data_dir_component())
        components.append(self._check_sqlite_component())
        components.append(self._check_run_block_component())
        components.extend(self._optional_components())

        for item in components:
            if item.health in {ComponentHealth.MISSING, ComponentHealth.MISCONFIGURED}:
                messages.append(item.detail)
            elif item.health is ComponentHealth.BLOCKED:
                messages.append(item.detail)

        optional_names = {
            "Groq (explicaciones)",
            "Mem0 y Qdrant",
        }
        if self.offer_source_mode is OfferSourceMode.FILE:
            optional_names.add("Google Chrome")
        required_ok = all(
            item.health
            in {
                ComponentHealth.OK,
                ComponentHealth.OPTIONAL_OFF,
                ComponentHealth.OPTIONAL_READY,
            }
            for item in components
            if item.name not in optional_names
        )
        blocked = any(item.health is ComponentHealth.BLOCKED for item in components)
        ready = required_ok and not blocked
        if ready and not messages:
            messages.append(
                "El entorno obligatorio está listo. Los componentes opcionales "
                "no bloquean la ejecución."
            )
        return EnvironmentReport(
            ready=ready,
            components=tuple(components),
            messages=tuple(messages),
        )

    def run_daily_selection_notebook(self) -> NotebookExecutionView:
        """Ejecuta la selección y devuelve un resultado seguro para mostrar en HTML."""
        return run_notebook_worker_task(self._run_daily_selection_notebook_impl)

    def _run_daily_selection_notebook_impl(self) -> NotebookExecutionView:
        log_path = self.data_dir / "runs.jsonl"
        execution_id = new_notebook_execution_id()
        try:
            result = self.run_daily_selection(notebook_run_id=execution_id)
        except DailySelectionIncompleteError as exc:
            run_result, from_current = _notebook_run_result(
                log_path=log_path,
                execution_id=execution_id,
                result=exc.selection,
                execution_failed=False,
                close_incomplete=True,
            )
            return NotebookExecutionView(
                result=exc.selection,
                run_result=run_result,
                error_message=user_message_for_exception(exc),
                partial=True,
                run_result_from_current_execution=from_current,
            )
        except Exception as exc:
            run_result, from_current = _notebook_run_result(
                log_path=log_path,
                execution_id=execution_id,
                result=None,
                execution_failed=True,
            )
            return NotebookExecutionView(
                result=None,
                run_result=run_result,
                error_message=user_message_for_exception(exc),
                partial=False,
                run_result_from_current_execution=from_current,
            )
        display_result, history, recovered = self._historical_shortlist_for_display(
            result,
        )
        run_result, from_current = _notebook_run_result(
            log_path=log_path,
            execution_id=execution_id,
            result=display_result,
            execution_failed=False,
        )
        return NotebookExecutionView(
            result=display_result,
            run_result=run_result,
            error_message=None,
            partial=False,
            run_result_from_current_execution=from_current,
            recovered_from_history=recovered,
            historical_offers=history,
        )

    def notebook_linkedin_manual_login(self) -> NotebookLinkedInManualResult:
        """Abre Chrome visible; no automatiza LinkedIn ni quita bloqueos."""
        if not chrome_is_available():
            return NotebookLinkedInManualResult(
                message=(
                    "No se encontró Google Chrome. Instálalo antes de iniciar sesión "
                    "en LinkedIn."
                ),
                execution_blocked=False,
                ok=False,
            )
        blocker = FileRunBlocker(self.data_dir / "run-block")
        execution_blocked = blocker.blocked()

        def _open_chrome() -> None:
            session = ChromeSession(
                profile_dir=self.project_root / ".job-helper/chrome-profile",
                port_file=self.data_dir / "chrome-port",
            )
            session.first_login()

        try:
            run_notebook_worker_task(_open_chrome)
        except BrowserSessionError as exc:
            return NotebookLinkedInManualResult(
                message=user_message_for_exception(exc),
                execution_blocked=execution_blocked,
                ok=False,
            )
        except OSError:
            return NotebookLinkedInManualResult(
                message=(
                    "No se pudo abrir Chrome para la sesión manual. "
                    "Cierra otras ventanas del perfil dedicado e inténtalo de nuevo."
                ),
                execution_blocked=execution_blocked,
                ok=False,
            )

        if execution_blocked:
            return NotebookLinkedInManualResult(
                message=(
                    "Puedes revisar la sesión o las verificaciones en Chrome. La "
                    "ejecución automática sigue bloqueada hasta que borres "
                    "manualmente el fichero run-block si procede."
                ),
                execution_blocked=True,
            )
        return NotebookLinkedInManualResult(
            message=(
                "Chrome se cerró. Si iniciaste sesión en LinkedIn, puedes ejecutar la "
                "selección en modo habitual."
            ),
            execution_blocked=False,
        )

    def notebook_environment_html(self) -> str:
        return render_environment_html(self.inspect_notebook_environment())

    def cover_letter_template_text(self) -> str:
        path = self.project_root / COVER_LETTER_TEMPLATE_REL
        return load_cover_letter_template(path)

    def open_cover_letter_generator(self) -> CoverLetterGenerator | None:
        if not self._groq_allowed_for_run() or not self._groq_env_configured():
            return None
        return open_cover_letter_generator()

    def open_adapted_cv_generator(self) -> AdaptedCvGenerator | None:
        if not self._groq_allowed_for_run() or not self._groq_env_configured():
            return None
        return open_adapted_cv_generator()

    def open_cv_pdf_renderer(self) -> CvPdfRenderer:
        return ReportLabCvPdfRenderer()

    def cv_model_path(self) -> Path:
        if is_notebook_prueba_data_dir(
            self.data_dir,
            project_root=self.project_root,
        ):
            return self.project_root / CV_EXAMPLE_REL
        return self.project_root / CV_REL

    def load_cv_model_text(self) -> str | None:
        path = self.cv_model_path()
        try:
            return load_cv_model(path)
        except Exception:
            return None

    def groq_cover_letter_unavailable_message(self) -> str:
        if (
            self.offer_source_mode is OfferSourceMode.FILE
            and not self.prueba_groq_enabled
        ):
            return (
                "Groq está desactivado en modo prueba. Marca «Usar Groq en modo "
                "prueba» y ejecuta de nuevo la selección."
            )
        return (
            "Groq no está configurado. Añade GROQ_API_KEY y GROQ_MODEL al .env "
            "para generar cartas."
        )

    def _groq_allowed_for_run(self) -> bool:
        if self.offer_source_mode is OfferSourceMode.LINKEDIN:
            return True
        return self.prueba_groq_enabled

    def _groq_env_configured(self) -> bool:
        groq_key = os.environ.get("GROQ_API_KEY", "").strip()
        groq_model = os.environ.get("GROQ_MODEL", "").strip()
        return bool(groq_key and groq_model)

    def list_offer_document_fits(
        self,
        view: NotebookExecutionView,
    ) -> tuple[OfferFit, ...]:
        threshold = self._fit_threshold_or_default()
        return tuple(
            fit for fit in self.list_cover_letter_offers(view) if fit.score >= threshold
        )

    def generate_offer_documents_for_view(
        self,
        view: NotebookExecutionView,
        *,
        allow_overwrite: bool,
    ) -> tuple[DocumentWriteResult, ...]:
        criteria = self.load_criteria()
        profile_text = self.load_profile_text()
        cv_text = self.load_cv_model_text()
        cl_gen = self.open_cover_letter_generator()
        cv_gen = self.open_adapted_cv_generator()
        return generate_offer_documents(
            self.list_offer_document_fits(view),
            fit_threshold=criteria.limits.fit_threshold,
            criteria=criteria,
            profile_text=profile_text,
            cv_model_text=cv_text,
            cover_letter_template=self.cover_letter_template_text(),
            data_dir=self.data_dir,
            cover_letter_generator=cl_gen,
            adapted_cv_generator=cv_gen,
            cv_pdf_renderer=self.open_cv_pdf_renderer(),
            allow_overwrite=allow_overwrite,
            photo_reference=resolve_cv_photo_reference(self.project_root),
            cv_photo_path=resolve_cv_photo_path(self.project_root),
        )

    def list_cover_letter_offers(
        self,
        view: NotebookExecutionView,
    ) -> tuple[OfferFit, ...]:
        ordered: list[OfferFit] = []
        seen: set[str] = set()
        if view.result is not None:
            for fit in view.result.offers:
                if fit.offer.linkedin_id not in seen:
                    seen.add(fit.offer.linkedin_id)
                    ordered.append(fit)
        for fit in view.historical_offers:
            if fit.offer.linkedin_id not in seen:
                seen.add(fit.offer.linkedin_id)
                ordered.append(fit)
        return tuple(ordered)

    def notebook_selection_html(self, view: NotebookExecutionView) -> str:
        if view.result is None:
            empty = DailySelectionResult(offers=(), empty_message="")
            threshold = self._fit_threshold_or_default()
            summary = build_selection_summary(
                empty,
                fit_threshold=threshold,
                run_result=view.run_result or "failed",
            )
            return render_selection_html(
                empty,
                summary=summary,
                error_message=view.error_message,
                partial=view.partial,
            )
        threshold = self._fit_threshold_or_default()
        summary = build_selection_summary(
            view.result,
            fit_threshold=threshold,
            run_result=view.run_result,
            run_result_from_log=view.run_result_from_current_execution,
        )
        groq_ready = any(
            item.name == "Groq (explicaciones)"
            and item.health is ComponentHealth.OPTIONAL_READY
            for item in self.inspect_notebook_environment().components
        )
        return render_selection_html(
            view.result,
            summary=summary,
            error_message=view.error_message,
            partial=view.partial,
            historical_offers=view.historical_offers,
            recovered_from_history=view.recovered_from_history,
            groq_ready=groq_ready,
        )

    def _fit_threshold_or_default(self) -> int:
        try:
            return self.load_criteria().limits.fit_threshold
        except CriteriaLoadError:
            return 0

    def _check_profile_component(self) -> ComponentStatus:
        name = "Perfil profesional"
        path = self.profile_path
        if not path.is_file():
            return ComponentStatus(
                name=name,
                health=ComponentHealth.MISSING,
                detail=(
                    f"No se encontró el perfil en «{path}». "
                    "Copia profile.example.md a profile.md y edítalo."
                ),
            )
        try:
            text = self.load_profile_text()
        except ProfileLoadError as exc:
            return ComponentStatus(
                name=name,
                health=ComponentHealth.MISCONFIGURED,
                detail=exc.message,
            )
        if not text.strip():
            return ComponentStatus(
                name=name,
                health=ComponentHealth.MISCONFIGURED,
                detail="El fichero de perfil está vacío.",
            )
        return ComponentStatus(
            name=name,
            health=ComponentHealth.OK,
            detail=f"Perfil cargado desde «{path}».",
        )

    def _check_criteria_component(self) -> ComponentStatus:
        name = "Criterios de búsqueda"
        path = self.criteria_path
        if not path.is_file():
            return ComponentStatus(
                name=name,
                health=ComponentHealth.MISSING,
                detail=(
                    f"No se encontraron los criterios en «{path}». "
                    "Copia criteria.example.yaml a criteria.yaml."
                ),
            )
        try:
            self.load_criteria()
        except CriteriaLoadError as exc:
            return ComponentStatus(
                name=name,
                health=ComponentHealth.MISCONFIGURED,
                detail=exc.message,
            )
        return ComponentStatus(
            name=name,
            health=ComponentHealth.OK,
            detail=f"Criterios válidos en «{path}».",
        )

    def _check_data_dir_component(self) -> ComponentStatus:
        name = "Carpeta de datos"
        data_dir = self.data_dir
        try:
            data_dir.mkdir(parents=True, exist_ok=True)
            probe = data_dir / ".write-probe"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
        except OSError:
            return ComponentStatus(
                name=name,
                health=ComponentHealth.MISCONFIGURED,
                detail=f"No se puede escribir en la carpeta «{data_dir}».",
            )
        if is_notebook_prueba_data_dir(data_dir, project_root=self.project_root):
            detail = (
                f"Modo prueba: almacén aislado en «{data_dir}» "
                "(independiente del modo habitual)."
            )
        else:
            detail = f"Carpeta de datos operativa: «{data_dir}»."
        return ComponentStatus(
            name=name,
            health=ComponentHealth.OK,
            detail=detail,
        )

    def _check_sqlite_component(self) -> ComponentStatus:
        name = "SQLite (estado de ofertas)"
        db_path = self.data_dir / "offer-scores.sqlite"
        try:
            self._score_store().seen_ids()
        except Exception:
            return ComponentStatus(
                name=name,
                health=ComponentHealth.MISCONFIGURED,
                detail="No se pudo abrir el almacén SQLite de puntuaciones.",
            )
        return ComponentStatus(
            name=name,
            health=ComponentHealth.OK,
            detail=f"Almacén SQLite accesible en «{db_path}».",
        )

    def _check_run_block_component(self) -> ComponentStatus:
        name = "Bloqueo de ejecución"
        blocker = FileRunBlocker(self.data_dir / "run-block")
        if blocker.blocked():
            return ComponentStatus(
                name=name,
                health=ComponentHealth.BLOCKED,
                detail=(
                    "La ejecución está bloqueada (fichero run-block). "
                    "Revisa LinkedIn o el último riesgo detectado y borra el bloqueo "
                    "solo si procede."
                ),
            )
        return ComponentStatus(
            name=name,
            health=ComponentHealth.OK,
            detail="No hay bloqueo activo.",
        )

    def _optional_components(self) -> list[ComponentStatus]:
        if (
            self.offer_source_mode is OfferSourceMode.FILE
            and not self.prueba_groq_enabled
        ):
            groq = ComponentStatus(
                name="Groq (explicaciones)",
                health=ComponentHealth.OPTIONAL_OFF,
                detail=(
                    "Modo prueba: Groq desactivado por defecto. Actívalo en el "
                    "notebook para probar explicaciones y cartas con datos ficticios."
                ),
            )
        elif self._groq_env_configured():
            groq = ComponentStatus(
                name="Groq (explicaciones)",
                health=ComponentHealth.OPTIONAL_READY,
                detail=(
                    "Variables de Groq presentes; explicaciones de encaje y cartas "
                    "de presentación bajo demanda en el notebook."
                ),
            )
        else:
            groq = ComponentStatus(
                name="Groq (explicaciones)",
                health=ComponentHealth.OPTIONAL_OFF,
                detail=(
                    "Groq no configurado: la puntuación y la selección siguen; "
                    "las explicaciones aparecerán como «sin evaluar»."
                ),
            )
        url = os.environ.get("QDRANT_URL", "").strip() or "http://localhost:6333"
        mem0 = ComponentStatus(
            name="Mem0 y Qdrant",
            health=ComponentHealth.OPTIONAL_OFF,
            detail=(
                "Memoria auxiliar opcional. Si Qdrant no responde en "
                f"«{url}», Job-Helper usa memoria nula y continúa con SQLite."
            ),
        )
        items = [groq, mem0]
        if self.offer_source_mode is OfferSourceMode.LINKEDIN:
            items.append(self._check_chrome_component())
        return items

    def _check_chrome_component(self) -> ComponentStatus:
        name = "Google Chrome"
        if chrome_is_available():
            return ComponentStatus(
                name=name,
                health=ComponentHealth.OK,
                detail=(
                    "Chrome detectado. Sesión de LinkedIn en "
                    f"«{self.project_root / '.job-helper/chrome-profile'}»."
                ),
            )
        return ComponentStatus(
            name=name,
            health=ComponentHealth.MISCONFIGURED,
            detail=(
                "No se encontró Google Chrome en las rutas habituales de Windows. "
                "Instálalo antes de ejecutar el modo habitual."
            ),
        )

    def _score_store(self) -> OfferScoreStore:
        return SqliteOfferScoreStore(self.data_dir / "offer-scores.sqlite")

    def _offer_memory(self) -> OfferMemory:
        return open_offer_memory(data_dir=self.data_dir)


def _try_finish_run(brake: RunBrake, *, result: str) -> None:
    if brake.is_run_active():
        brake.finish(result=result)


def notebook_loading_html(message: str = "Ejecutando búsqueda…") -> str:
    return render_loading_html(message=message)


def notebook_info_html(message: str) -> str:
    return render_info_html(message)


def notebook_error_html(message: str) -> str:
    return render_error_html(message)


def reset_notebook_prueba_data(
    *,
    project_root: Path | None = None,
) -> Path:
    """Reinicia solo el almacén del modo prueba (``data/notebook-prueba``)."""
    root = project_root or find_project_root()
    target = notebook_test_data_dir(project_root=root)
    validate_notebook_sandbox_target(target=target, project_root=root)
    lock_path = target / "run.lock"
    lock = FileRunLock(lock_path)
    try:
        lock.acquire()
    except RunLockError as exc:
        raise NotebookSandboxBusyError(
            "Hay una ejecución en curso sobre el almacén de prueba; "
            "no se pueden reiniciar los datos ahora."
        ) from exc
    try:
        return clear_notebook_sandbox_directory(target, preserve_lock=lock_path)
    finally:
        lock.release()


def build_app_for_notebook_mode(
    mode: NotebookExecutionMode | str,
    *,
    project_root: Path | None = None,
    prueba_groq_enabled: bool = False,
) -> JobHelperApp:
    """Construye la aplicación según el modo elegido en el notebook."""
    resolved = (
        mode if isinstance(mode, NotebookExecutionMode) else NotebookExecutionMode(mode)
    )
    root = project_root or find_project_root()
    if resolved is NotebookExecutionMode.PRUEBA:
        return build_app(
            project_root=root,
            offer_source_mode=OfferSourceMode.FILE,
            fixtures_root=NOTEBOOK_TEST_FIXTURES_REL,
            criteria_path=NOTEBOOK_TEST_CRITERIA_REL,
            profile_path=NOTEBOOK_TEST_PROFILE_REL,
            data_dir=NOTEBOOK_TEST_DATA_REL,
            prueba_groq_enabled=prueba_groq_enabled,
        )
    return build_app(project_root=root)


def build_app(
    *,
    project_root: Path | None = None,
    criteria_path: Path | str = Path("criteria.yaml"),
    profile_path: Path | str = Path("profile.md"),
    data_dir: Path | str = Path("data"),
    offer_source_mode: OfferSourceMode | str = OfferSourceMode.LINKEDIN,
    fixtures_root: Path | str | None = None,
    prueba_groq_enabled: bool = False,
) -> JobHelperApp:
    """Construye la aplicación con rutas locales por defecto."""
    root = project_root or find_project_root()
    resolved_mode = (
        offer_source_mode
        if isinstance(offer_source_mode, OfferSourceMode)
        else OfferSourceMode(offer_source_mode)
    )
    resolved_fixtures = (
        resolve_project_path(fixtures_root, project_root=root)
        if fixtures_root is not None
        else None
    )
    return JobHelperApp(
        project_root=root,
        criteria_path=resolve_project_path(criteria_path, project_root=root),
        profile_path=resolve_project_path(profile_path, project_root=root),
        data_dir=resolve_project_path(data_dir, project_root=root),
        offer_source_mode=resolved_mode,
        fixtures_root=resolved_fixtures,
        prueba_groq_enabled=prueba_groq_enabled,
    )


def _notebook_run_result(
    *,
    log_path: Path,
    execution_id: str,
    result: DailySelectionResult | None,
    execution_failed: bool,
    close_incomplete: bool = False,
) -> tuple[str, bool]:
    logged = read_run_result_for_id(log_path, execution_id)
    if logged is not None:
        return logged, True
    if close_incomplete:
        return RUN_RESULT_FAILED, False
    if execution_failed:
        return RUN_RESULT_FAILED, False
    if result is None:
        return RUN_RESULT_FAILED, False
    if result.has_offers:
        return RUN_RESULT_COMPLETED, False
    return RUN_RESULT_COMPLETED_EMPTY, False
