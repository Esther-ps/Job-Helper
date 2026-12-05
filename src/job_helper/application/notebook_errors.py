"""Mensajes comprensibles para errores de ejecución en el notebook."""

from __future__ import annotations

from job_helper.application.browser_session import BrowserSessionError
from job_helper.application.daily_offer_selection import DailySelectionIncompleteError
from job_helper.application.offer_scoring import OfferScoreStoreError
from job_helper.application.run_brake import RiskDetectedError, RunBlockedError
from job_helper.application.run_lock import RunLockError
from job_helper.shared.errors import CriteriaLoadError, DomainError, ProfileLoadError


def user_message_for_exception(exc: BaseException) -> str:
    """Traduce una excepción a texto seguro para mostrar en el notebook."""
    if isinstance(exc, DailySelectionIncompleteError):
        return (
            f"{exc.message} Las ofertas calculadas se muestran abajo; "
            "revisa el cierre de Chrome o el registro en runs.jsonl."
        )
    if isinstance(exc, RunBlockedError):
        return str(exc)
    if isinstance(exc, RunLockError):
        return (
            "Hay otra ejecución de Job-Helper en curso sobre la misma carpeta "
            "de datos. Espera a que termine o cierra la otra sesión."
        )
    if isinstance(exc, RiskDetectedError):
        return str(exc)
    if isinstance(exc, BrowserSessionError):
        hint = f" {exc.hint}" if exc.hint else ""
        return f"{exc.message}{hint}"
    if isinstance(exc, OfferScoreStoreError):
        return exc.message
    if isinstance(exc, (CriteriaLoadError, ProfileLoadError)):
        return exc.message
    if isinstance(exc, DomainError):
        return exc.message
    return (
        "La ejecución no pudo completarse. Revisa la configuración, los datos "
        "locales y la sección de resolución de problemas del notebook."
    )
