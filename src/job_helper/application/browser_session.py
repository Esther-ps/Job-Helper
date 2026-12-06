"""Puerto de sesión de navegador y su error técnico."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


class BrowserSessionError(Exception):
    """Error técnico genérico de la sesión de navegador.

    Conserva la causa cuando la recibe; su mensaje no incluye la
    cookie, el perfil ni detalles internos.
    """

    def __init__(
        self,
        *,
        message: str,
        hint: str = "",
        cause: BaseException | None = None,
        discard_reason: str | None = None,
    ) -> None:
        self.message = message
        self.hint = hint
        self.discard_reason = discard_reason
        parts = [message]
        if hint:
            parts.append(hint)
        super().__init__(" ".join(parts))
        if cause is not None:
            self.__cause__ = cause


@runtime_checkable
class BrowserSession(Protocol):
    """Sesión de navegador del lado de la aplicación.

    El contrato vale para cualquier navegador, con o sin protocolo
    de depuración propio: los nombres no mencionan la tecnología de
    conexión. ``start()`` arranca el navegador como proceso normal
    con su perfil; ``connect()`` conecta con el navegador ya
    arrancado y comprueba la sesión; ``first_login()`` abre el
    navegador a mano para iniciar sesión y no automatiza ningún
    paso; ``close()`` libera la sesión y es utilizable en la ruta de
    error.
    """

    def start(self) -> None: ...

    def connect(self) -> None: ...

    def first_login(self) -> None: ...

    def close(self) -> None: ...
