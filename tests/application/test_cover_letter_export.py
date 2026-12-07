from pathlib import Path

import pytest

from job_helper.application.cover_letter_errors import CoverLetterServiceError
from job_helper.application.cover_letter_export import export_cover_letter_markdown

_LETTER = """**Asunto: Candidatura**

Estimado equipo:

Texto breve.

Atentamente.
"""


def test_export_refuses_overwrite_without_confirmation(tmp_path: Path) -> None:
    target = tmp_path / "carta.md"
    target.write_text("anterior", encoding="utf-8")
    with pytest.raises(CoverLetterServiceError, match="sobrescritura"):
        export_cover_letter_markdown(target, _LETTER, allow_overwrite=False)


def test_export_overwrites_when_confirmed(tmp_path: Path) -> None:
    target = tmp_path / "carta.md"
    target.write_text("anterior", encoding="utf-8")
    export_cover_letter_markdown(target, _LETTER, allow_overwrite=True)
    assert "Texto breve" in target.read_text(encoding="utf-8")
