"""Carga de profile.md desde disco local."""

from __future__ import annotations

from pathlib import Path

import pytest

from job_helper.infrastructure.storage.profile import load_profile
from job_helper.shared.errors import ProfileLoadError


def test_load_profile_reads_markdown(tmp_path: Path) -> None:
    path = tmp_path / "profile.md"
    content = "# Perfil\n\nDesarrolladora backend con Python."
    path.write_text(content, encoding="utf-8")

    assert load_profile(path) == content


def test_missing_profile_raises(tmp_path: Path) -> None:
    missing = tmp_path / "profile.md"
    with pytest.raises(ProfileLoadError) as exc_info:
        load_profile(missing)
    assert exc_info.value.code == "profile.load.missing"


def test_empty_profile_is_invalid(tmp_path: Path) -> None:
    path = tmp_path / "profile.md"
    path.write_text("   \n", encoding="utf-8")
    with pytest.raises(ProfileLoadError) as exc_info:
        load_profile(path)
    assert exc_info.value.code == "profile.load.invalid"


def test_unreadable_profile_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "profile.md"
    path.write_text("contenido", encoding="utf-8")

    def fail_read(self: Path, encoding: str = "utf-8") -> str:
        if self.resolve() == path.resolve():
            raise OSError("simulated read failure")
        return self.read_bytes().decode(encoding)

    monkeypatch.setattr(Path, "read_text", fail_read)

    with pytest.raises(ProfileLoadError) as exc_info:
        load_profile(path)
    assert exc_info.value.code == "profile.load.unreadable"
    assert isinstance(exc_info.value.__cause__, OSError)
