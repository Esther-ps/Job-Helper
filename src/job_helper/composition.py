"""Raíz de composición: adaptadores concretos y caso de uso de selección diaria."""

from __future__ import annotations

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


class OfferSourceMode(StrEnum):
    FILE = "file"
    LINKEDIN = "linkedin"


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

    def _score_store(self) -> OfferScoreStore:
        return SqliteOfferScoreStore(self.data_dir / "offer-scores.sqlite")

    def _offer_memory(self) -> OfferMemory:
        return open_offer_memory(data_dir=self.data_dir)


def _try_finish_run(brake: RunBrake, *, result: str) -> None:
    if brake.is_run_active():
        brake.finish(result=result)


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
