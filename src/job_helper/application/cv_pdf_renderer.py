"""Puerto de renderizado PDF del currículum adaptado (implementación en ronda 2)."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from job_helper.domain.adapted_cv import AdaptedCv


@runtime_checkable
class CvPdfRenderer(Protocol):
    def render(
        self,
        cv: AdaptedCv,
        *,
        photo_path: Path | None,
        output_language: str,
    ) -> bytes: ...
