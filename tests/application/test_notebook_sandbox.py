"""Reinicio del almacén de modo prueba."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from job_helper.application.notebook_sandbox import (
    UnsafeNotebookSandboxError,
    clear_notebook_sandbox_directory,
    reset_notebook_test_data,
    validate_notebook_sandbox_target,
)
from job_helper.composition import reset_notebook_prueba_data
from job_helper.infrastructure.storage.run_lock import FileRunLock


def _job_helper_root(tmp_path: Path) -> Path:
    (tmp_path / "pyproject.toml").write_text('name = "job-helper"\n', encoding="utf-8")
    return tmp_path


def test_reset_notebook_test_data_only_touches_sandbox(tmp_path: Path) -> None:
    root = _job_helper_root(tmp_path)
    real_data = root / "data"
    real_data.mkdir(parents=True)
    (real_data / "offer-scores.sqlite").write_bytes(b"real")
    sandbox = real_data / "notebook-prueba"
    sandbox.mkdir()
    (sandbox / "offer-scores.sqlite").write_bytes(b"test")

    reset_notebook_test_data(project_root=root)

    assert (real_data / "offer-scores.sqlite").read_bytes() == b"real"
    assert sandbox.is_dir()
    assert not (sandbox / "offer-scores.sqlite").exists()


def test_reset_prueba_data_normal_clears_content(tmp_path: Path) -> None:
    root = _job_helper_root(tmp_path)
    sandbox = root / "data" / "notebook-prueba"
    sandbox.mkdir(parents=True)
    (sandbox / "runs.jsonl").write_text("x\n", encoding="utf-8")

    path = reset_notebook_prueba_data(project_root=root)

    assert path == sandbox
    assert sandbox.is_dir()
    assert not (sandbox / "runs.jsonl").exists()


def test_reset_prueba_data_blocked_while_run_lock_held(tmp_path: Path) -> None:
    root = _job_helper_root(tmp_path)
    sandbox = root / "data" / "notebook-prueba"
    sandbox.mkdir(parents=True)
    lock = FileRunLock(sandbox / "run.lock")
    lock.acquire()
    try:
        with pytest.raises(Exception) as raised:
            reset_notebook_prueba_data(project_root=root)
        assert "ejecución en curso" in str(raised.value).lower()
    finally:
        lock.release()


def test_clear_preserves_active_run_lock_file(tmp_path: Path) -> None:
    root = _job_helper_root(tmp_path)
    sandbox = root / "data" / "notebook-prueba"
    sandbox.mkdir(parents=True)
    lock_path = sandbox / "run.lock"
    (sandbox / "runs.jsonl").write_text("old\n", encoding="utf-8")
    lock = FileRunLock(lock_path)
    lock.acquire()
    try:
        clear_notebook_sandbox_directory(sandbox, preserve_lock=lock_path)
        assert lock_path.is_file()
        assert not (sandbox / "runs.jsonl").exists()
    finally:
        lock.release()


def test_validate_rejects_symlink_in_sandbox_path(tmp_path: Path) -> None:
    root = _job_helper_root(tmp_path)
    data = root / "data"
    data.mkdir(parents=True)
    real = data / "real-sandbox"
    real.mkdir()
    link = data / "notebook-prueba"
    try:
        os.symlink(real, link, target_is_directory=True)
    except OSError:
        pytest.skip("Este entorno no permite crear enlaces simbólicos")
    with pytest.raises(UnsafeNotebookSandboxError, match="enlace|junction"):
        validate_notebook_sandbox_target(target=link, project_root=root)


def test_validate_rejects_resolved_path_outside_data_dir(tmp_path: Path) -> None:
    root = _job_helper_root(tmp_path)
    data = root / "data"
    data.mkdir(parents=True)
    outside = tmp_path / "outside-victim"
    outside.mkdir()
    link = data / "notebook-prueba"
    try:
        os.symlink(outside, link, target_is_directory=True)
    except OSError:
        pytest.skip("Este entorno no permite crear enlaces simbólicos")
    with pytest.raises(UnsafeNotebookSandboxError):
        validate_notebook_sandbox_target(target=link, project_root=root)


def test_validate_rejects_junction_on_windows(tmp_path: Path) -> None:
    if os.name != "nt":
        pytest.skip("Junctions de directorio son específicos de Windows")
    root = _job_helper_root(tmp_path)
    data = root / "data"
    data.mkdir(parents=True)
    victim = tmp_path / "victim"
    victim.mkdir()
    junction = data / "notebook-prueba"
    try:
        import subprocess

        subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(junction), str(victim)],
            check=True,
            capture_output=True,
        )
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("No se pudo crear un junction de prueba")
    with pytest.raises(UnsafeNotebookSandboxError, match="enlace|junction"):
        validate_notebook_sandbox_target(target=junction, project_root=root)


def test_validate_rejects_wrong_directory(tmp_path: Path) -> None:
    root = _job_helper_root(tmp_path)
    rogue = root / "data" / "other"
    rogue.mkdir(parents=True)
    with pytest.raises(UnsafeNotebookSandboxError):
        validate_notebook_sandbox_target(target=rogue, project_root=root)
