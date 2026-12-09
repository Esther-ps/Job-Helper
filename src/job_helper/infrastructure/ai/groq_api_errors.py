"""Mensajes seguros para fallos del cliente Groq (sin claves ni detalle interno)."""

from __future__ import annotations


def groq_safe_user_message(exc: BaseException) -> str:
    name = type(exc).__name__
    if name == "AuthenticationError":
        return (
            "Groq rechazó la autenticación. Revisa GROQ_API_KEY en el .env "
            "e inténtalo de nuevo."
        )
    if name == "PermissionDeniedError":
        return (
            "Groq rechazó el acceso al modelo. Revisa GROQ_MODEL y tu cuenta "
            "e inténtalo de nuevo."
        )
    if name in ("RateLimitError", "APIStatusError"):
        status = getattr(exc, "status_code", None)
        if status == 429:
            return (
                "Groq ha alcanzado el límite de uso. Espera unos minutos "
                "e inténtalo de nuevo."
            )
        if status in (401, 403):
            return (
                "Groq rechazó la solicitud. Revisa GROQ_API_KEY y GROQ_MODEL "
                "en el .env."
            )
        if status is not None and status >= 500:
            return (
                "Groq no está disponible en este momento. Inténtalo de nuevo más tarde."
            )
    if name in ("APIConnectionError", "APITimeoutError", "TimeoutError"):
        return "No se pudo conectar con Groq. Comprueba tu red e inténtalo de nuevo."
    return "El proveedor Groq no completó la solicitud. Inténtalo de nuevo más tarde."
