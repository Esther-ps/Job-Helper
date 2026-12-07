"""Errores de generación y exportación de cartas (mensajes seguros para el usuario)."""

from __future__ import annotations


class CoverLetterServiceError(Exception):
    """Fallo al generar o exportar; el mensaje no incluye datos personales."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def user_message_for_cover_letter_exception(exc: BaseException) -> str:
    if isinstance(exc, CoverLetterServiceError):
        return exc.message
    return "No se pudo generar la carta. Revisa Groq en el .env e inténtalo de nuevo."
