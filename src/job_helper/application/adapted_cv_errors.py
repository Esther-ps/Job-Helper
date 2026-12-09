"""Errores de generación del currículum adaptado (mensajes seguros)."""

from __future__ import annotations


class AdaptedCvServiceError(Exception):
    """Fallo al generar o exportar el CV; el mensaje no incluye datos personales."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class AdaptedCvMissingModelError(AdaptedCvServiceError):
    """CV modelo ausente; no se llama a Groq."""


def user_message_for_adapted_cv_exception(exc: BaseException) -> str:
    if isinstance(exc, AdaptedCvServiceError):
        return exc.message
    return (
        "No se pudo generar el currículum. Revisa Groq en el .env e inténtalo de nuevo."
    )
