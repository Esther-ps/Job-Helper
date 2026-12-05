"""Raíz de composición: adaptadores concretos y caso de uso de selección diaria."""

from __future__ import annotations

import os
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from job_helper.application.daily_offer_selection import (
    RUN_RESULT_FAILED,
    DailySelectionIncompleteError,
    DailySelectionResult,
    DailySelectionRun,
    format_daily_selection_report,
    run_daily_offer_selection,
)
from job_helper.application.daily_selection_recovery import (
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
from job_helper.application.notebook_presenter import (
    build_selection_summary,
    render_environment_html,
    render_selection_html,
)
from job_helper.application.notebook_run_log import read_last_run_result
from job_helper.application.offer_memory import OfferMemory
from job_helper.application.offer_score_store import OfferScoreStore
from job_helper.application.run_brake import (
    RiskDetectedError,
    RunBrake,
    RunPersistenceError,
    build_run_brake,
    ensure_run_not_blocked,
)
from job_helper.application.run_lock import RunLockError
from job_helper.domain.criteria import Criteria
from job_helper.infrastructure.ai.groq_fit_model import open_fit_explainer
from job_helper.infrastructure.ai.mem0_offer_memory import open_offer_memory
from job_helper.infrastructure.ai.null_offer_memory import NullOfferMemory
from job_helper.infrastructure.browser.chrome_session import ChromeSession
from job_helper.infrastructure.browser.linkedin_offer_source import (
    build_linkedin_offer_source,
)
from job_helper.infrastructure.storage.criteria import load_criteria
from job_helper.infrastructure.storage.file_offer_source import build_file_offer_source
from job_helper.infrastructure.storage.offer_score_sqlite import SqliteOfferScoreStore
from job_helper.infrastructure.storage.profile import load_profile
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


NOTEBOOK_TEST_DATA_DIR = Path("data/notebook-prueba")
NOTEBOOK_TEST_FIXTURES = Path("tests/fixtures/linkedin")
NOTEBOOK_TEST_CRITERIA = Path("tests/fixtures/criteria-backend-madrid.yaml")
NOTEBOOK_TEST_PROFILE = Path("profile.example.md")


@dataclass(frozen=True, slots=True)
class NotebookExecutionView:
    """Resultado de una ejecución iniciada desde Jupyter."""

    result: DailySelectionResult | None
    run_result: str | None
    error_message: str | None
    partial: bool


@dataclass(slots=True)
class JobHelperApp:
    """Punto de entrada: carga datos locales y ejecuta la selección diaria."""

    criteria_path: Path
    profile_path: Path
    data_dir: Path
    offer_source_mode: OfferSourceMode
    fixtures_root: Path | None = None

    def load_criteria(self) -> Criteria:
        return load_criteria(self.criteria_path)

    def load_profile_text(self) -> str:
        return load_profile(self.profile_path)

    def run_daily_selection(self) -> DailySelectionResult:
        blocker = FileRunBlocker(self.data_dir / "run-block")
        log_writer = JsonRunLog(self.data_dir / "runs.jsonl")
        brake = build_run_brake(blocker, log_writer)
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
                profile_dir=Path(".job-helper/chrome-profile"),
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
        """Modo fichero: sin red; Groq y Mem0 desactivados explícitamente."""
        root = self.fixtures_root or Path("tests/fixtures/linkedin")
        source = build_file_offer_source(root)
        offer_memory: OfferMemory = NullOfferMemory()
        fit_explainer: FitExplainer | None = None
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
            "Google Chrome",
        }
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
        try:
            result = self.run_daily_selection()
        except DailySelectionIncompleteError as exc:
            run_result = read_last_run_result(self.data_dir / "runs.jsonl")
            return NotebookExecutionView(
                result=exc.selection,
                run_result=run_result,
                error_message=user_message_for_exception(exc),
                partial=True,
            )
        except Exception as exc:
            return NotebookExecutionView(
                result=None,
                run_result=read_last_run_result(self.data_dir / "runs.jsonl"),
                error_message=user_message_for_exception(exc),
                partial=False,
            )
        return NotebookExecutionView(
            result=result,
            run_result=read_last_run_result(self.data_dir / "runs.jsonl"),
            error_message=None,
            partial=False,
        )

    def notebook_environment_html(self) -> str:
        return render_environment_html(self.inspect_notebook_environment())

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
            )
        threshold = self._fit_threshold_or_default()
        summary = build_selection_summary(
            view.result,
            fit_threshold=threshold,
            run_result=view.run_result,
        )
        return render_selection_html(
            view.result,
            summary=summary,
            error_message=view.error_message,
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
        return ComponentStatus(
            name=name,
            health=ComponentHealth.OK,
            detail=f"Carpeta de datos operativa: «{data_dir}».",
        )

    def _check_sqlite_component(self) -> ComponentStatus:
        name = "SQLite (estado de ofertas)"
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
            detail="Almacén SQLite accesible.",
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
        groq_key = os.environ.get("GROQ_API_KEY", "").strip()
        groq_model = os.environ.get("GROQ_MODEL", "").strip()
        if groq_key and groq_model:
            groq = ComponentStatus(
                name="Groq (explicaciones)",
                health=ComponentHealth.OPTIONAL_READY,
                detail=(
                    "Variables de Groq presentes; las explicaciones se intentarán "
                    "en modo habitual."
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
            items.append(
                ComponentStatus(
                    name="Google Chrome",
                    health=ComponentHealth.OK,
                    detail=(
                        "Modo habitual: se necesita Chrome instalado y sesión de "
                        "LinkedIn en el perfil dedicado (.job-helper/chrome-profile)."
                    ),
                )
            )
        return items

    def _score_store(self) -> OfferScoreStore:
        return SqliteOfferScoreStore(self.data_dir / "offer-scores.sqlite")

    def _offer_memory(self) -> OfferMemory:
        return open_offer_memory(data_dir=self.data_dir)


def _try_finish_run(brake: RunBrake, *, result: str) -> None:
    if brake.is_run_active():
        brake.finish(result=result)


def build_app_for_notebook_mode(mode: NotebookExecutionMode | str) -> JobHelperApp:
    """Construye la aplicación según el modo elegido en el notebook."""
    resolved = (
        mode if isinstance(mode, NotebookExecutionMode) else NotebookExecutionMode(mode)
    )
    if resolved is NotebookExecutionMode.PRUEBA:
        return build_app(
            offer_source_mode=OfferSourceMode.FILE,
            fixtures_root=NOTEBOOK_TEST_FIXTURES,
            criteria_path=NOTEBOOK_TEST_CRITERIA,
            profile_path=NOTEBOOK_TEST_PROFILE,
            data_dir=NOTEBOOK_TEST_DATA_DIR,
        )
    return build_app()


def build_app(
    *,
    criteria_path: Path | str = Path("criteria.yaml"),
    profile_path: Path | str = Path("profile.md"),
    data_dir: Path | str = Path("data"),
    offer_source_mode: OfferSourceMode | str = OfferSourceMode.LINKEDIN,
    fixtures_root: Path | str | None = None,
) -> JobHelperApp:
    """Construye la aplicación con rutas locales por defecto."""
    resolved_mode = (
        offer_source_mode
        if isinstance(offer_source_mode, OfferSourceMode)
        else OfferSourceMode(offer_source_mode)
    )
    resolved_fixtures = Path(fixtures_root) if fixtures_root is not None else None
    return JobHelperApp(
        criteria_path=Path(criteria_path),
        profile_path=Path(profile_path),
        data_dir=Path(data_dir),
        offer_source_mode=resolved_mode,
        fixtures_root=resolved_fixtures,
    )
