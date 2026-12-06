"""Volcado local de HTML de fichas cuando falla la extracción (solo diagnóstico)."""

from __future__ import annotations

from pathlib import Path

_DEFAULT_DATA_ROOT = Path("data")


def save_job_detail_html(
    *,
    linkedin_id: str,
    html: str,
    data_root: Path | str = _DEFAULT_DATA_ROOT,
) -> Path | None:
    """Guarda el HTML bajo ``data/debug/linkedin-detail/{id}.html`` (gitignored)."""
    target = Path(data_root) / "debug" / "linkedin-detail" / f"{linkedin_id}.html"
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(html, encoding="utf-8")
    except OSError:
        return None
    return target