"""Validación de textos del explicador antes de persistirlos."""

from __future__ import annotations

import re

from job_helper.application.fit_explainer import FitExplanation

_MAX_EXPLANATION_LEN = 4_000
_MAX_LIST_ITEMS = 30
_MAX_ITEM_LEN = 500
_SECRET_PATTERN = re.compile(
    r"(gsk_[A-Za-z0-9]{10,}|sk-[A-Za-z0-9]{10,}|"
    r"GROQ_API_KEY\s*=\s*\S+|api[_-]?key\s*[:=]\s*\S+)",
    flags=re.IGNORECASE,
)
_CONTACT_PATTERN = re.compile(
    r"[\w.+-]+@[\w.-]+\.\w{2,}|"
    r"\+?\d[\d\s().\-]{8,}\d|"
    r"\b(linkedin\.com/in/|wa\.me/|t\.me/)\S+",
    flags=re.IGNORECASE,
)


def sanitize_fit_explanation(raw: FitExplanation) -> FitExplanation:
    """Descarta explicaciones inválidas, con contacto o que parezcan secretos."""
    if _contains_forbidden(raw.explanation):
        return _empty_explanation()
    explanation = _clean_text(raw.explanation, max_len=_MAX_EXPLANATION_LEN)
    if not explanation:
        return _empty_explanation()
    strengths = _clean_phrase_list(raw.strengths)
    unmet = _clean_phrase_list(raw.unmet_requirements)
    return FitExplanation(
        explanation=explanation,
        strengths=strengths,
        unmet_requirements=unmet,
    )


def _empty_explanation() -> FitExplanation:
    return FitExplanation(explanation="", strengths=(), unmet_requirements=())


def _contains_forbidden(value: str) -> bool:
    return bool(_SECRET_PATTERN.search(value) or _CONTACT_PATTERN.search(value))


def _clean_phrase_list(items: tuple[str, ...]) -> tuple[str, ...]:
    cleaned: list[str] = []
    for item in items[:_MAX_LIST_ITEMS]:
        text = _clean_text(str(item), max_len=_MAX_ITEM_LEN)
        if not text or _contains_forbidden(text):
            continue
        cleaned.append(text)
    return tuple(cleaned)


def _clean_text(value: str, *, max_len: int) -> str:
    stripped = value.strip()
    if not stripped:
        return ""
    without_controls = "".join(
        char for char in stripped if char == "\n" or char.isprintable()
    ).strip()
    if len(without_controls) > max_len:
        return without_controls[:max_len].rstrip()
    return without_controls
