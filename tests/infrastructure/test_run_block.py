"""Pruebas del bloqueo persistente con ficheros reales."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from job_helper.application.run_blocker import RunBlocker
from job_helper.infrastructure.storage.run_block import FileRunBlocker

_BLOCKED_AT = datetime(
    2026,
    12,
    2,
    11,
    30,
    tzinfo=timezone(timedelta(hours=2)),
)


def test_blocked_solo_depende_de_la_existencia_del_fichero(tmp_path: Path) -> None:
    path = tmp_path / "data" / "run-block"
    blocker = FileRunBlocker(path)
    assert not blocker.blocked()

    path.parent.mkdir()
    path.write_text("contenido arbitrario, no JSON", encoding="utf-8")

    assert blocker.blocked()
    assert path.read_text(encoding="utf-8") == "contenido arbitrario, no JSON"


def test_block_escribe_la_senal_y_la_fecha_en_utc(tmp_path: Path) -> None:
    path = tmp_path / "data" / "run-block"
    blocker = FileRunBlocker(path)

    blocker.block(signal="captcha", when=_BLOCKED_AT)

    assert isinstance(blocker, RunBlocker)
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "signal": "captcha",
        "blocked_at": "2026-12-02T09:30:00+00:00",
    }


def test_file_run_blocker_no_borra_el_fichero(tmp_path: Path) -> None:
    path = tmp_path / "data" / "run-block"
    blocker = FileRunBlocker(path)
    blocker.block(signal="session_closed", when=_BLOCKED_AT)
    original = path.read_bytes()

    assert blocker.blocked()
    assert path.read_bytes() == original
    assert not hasattr(blocker, "unblock")


def test_block_propaga_file_exists_error(tmp_path: Path) -> None:
    parent = tmp_path / "data"
    parent.write_text("no es un directorio", encoding="utf-8")
    blocker = FileRunBlocker(parent / "run-block")

    with pytest.raises(FileExistsError):
        blocker.block(signal="captcha", when=_BLOCKED_AT)

    assert parent.read_text(encoding="utf-8") == "no es un directorio"
