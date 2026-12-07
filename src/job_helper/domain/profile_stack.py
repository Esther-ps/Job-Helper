"""Tecnologías del perfil (sección Stack), sin palabras irrelevantes del resto."""

from __future__ import annotations

import re
from dataclasses import dataclass

from job_helper.domain.text_matching import normalize_text

_SECTION = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)
_SUBSECTION = re.compile(r"^###\s+(.+?)\s*$", re.MULTILINE)
_PHRASE_SPLIT = re.compile(r"[,;\n]+")
_AND_SPLIT = re.compile(r"\s+y\s+", flags=re.IGNORECASE)
_BULLET_PREFIX = re.compile(r"^[\s]*[-*•]\s+")
_MARKDOWN_EMPHASIS = re.compile(r"\*+")
_COLON_SPLIT = re.compile(r":\s*")
_MAX_SCORING_PHRASE_CHARS = 64

_MASTERED_TITLE = "dominado"
_LEARNING_TITLE = "en aprendizaje"


@dataclass(frozen=True, slots=True)
class StackTechnologies:
    """Frases de tecnología declaradas bajo Stack."""

    mastered: tuple[str, ...]
    learning: tuple[str, ...]


def parse_tech_stack_for_scoring(profile_text: str) -> StackTechnologies:
    """Stack de desarrollo para encaje técnico (solo «En aprendizaje», frases acotadas)."""
    stack_body = _major_section_body(profile_text, "Stack")
    if stack_body is None:
        return StackTechnologies(mastered=(), learning=())
    learning = _subsection_phrases(stack_body, _LEARNING_TITLE)
    return StackTechnologies(
        mastered=(),
        learning=_refine_scoring_phrases(learning),
    )


def parse_stack_technologies(profile_text: str) -> StackTechnologies:
    """Extrae tecnologías dominadas y en aprendizaje de la sección ## Stack."""
    stack_body = _major_section_body(profile_text, "Stack")
    if stack_body is None:
        return StackTechnologies(mastered=(), learning=())
    return StackTechnologies(
        mastered=_subsection_phrases(stack_body, _MASTERED_TITLE),
        learning=_subsection_phrases(stack_body, _LEARNING_TITLE),
    )


def _major_section_body(text: str, title: str) -> str | None:
    normalized_title = normalize_text(title)
    matches = list(_SECTION.finditer(text))
    for index, match in enumerate(matches):
        heading = normalize_text(match.group(1))
        if heading != normalized_title:
            continue
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        return text[start:end].strip()
    return None


def _subsection_phrases(section_body: str, subsection_title: str) -> tuple[str, ...]:
    normalized_title = normalize_text(subsection_title)
    matches = list(_SUBSECTION.finditer(section_body))
    for index, match in enumerate(matches):
        heading = normalize_text(match.group(1))
        if heading != normalized_title:
            continue
        start = match.end()
        end = (
            matches[index + 1].start()
            if index + 1 < len(matches)
            else len(section_body)
        )
        return _split_technology_phrases(section_body[start:end])
    return ()


def _split_technology_phrases(body: str) -> tuple[str, ...]:
    stripped = body.strip()
    if not stripped:
        return ()
    text = _body_for_phrase_split(stripped)
    if not text:
        return ()
    seen: set[str] = set()
    ordered: list[str] = []
    for chunk in _PHRASE_SPLIT.split(text):
        chunk = _strip_markdown_bullet(chunk).rstrip(".")
        if not chunk:
            continue
        for part in _AND_SPLIT.split(chunk):
            phrase = _strip_markdown_bullet(part).rstrip(".")
            if not phrase:
                continue
            key = normalize_text(phrase)
            if key in seen:
                continue
            seen.add(key)
            ordered.append(phrase)
    return tuple(ordered)


def _strip_markdown_bullet(value: str) -> str:
    return _BULLET_PREFIX.sub("", value.strip()).strip()


def _body_for_phrase_split(body: str) -> str:
    """Si hay viñetas, solo esas líneas cuentan (ignora títulos de categoría sueltos)."""
    lines = body.splitlines()
    bullet_lines = [
        line for line in lines if _BULLET_PREFIX.match(line.strip())
    ]
    if bullet_lines:
        return "\n".join(bullet_lines)
    return body


def _refine_scoring_phrases(phrases: tuple[str, ...]) -> tuple[str, ...]:
    seen: set[str] = set()
    ordered: list[str] = []
    for raw in phrases:
        for candidate in _scoring_phrase_candidates(raw):
            key = normalize_text(candidate)
            if not key or key in seen:
                continue
            seen.add(key)
            ordered.append(candidate)
    return tuple(ordered)


def _scoring_phrase_candidates(raw: str) -> tuple[str, ...]:
    cleaned = _MARKDOWN_EMPHASIS.sub("", raw).strip()
    if not cleaned:
        return ()
    pieces: list[str] = []
    if len(cleaned) > _MAX_SCORING_PHRASE_CHARS and ":" in cleaned:
        _, _, tail = cleaned.partition(":")
        pieces.extend(_split_technology_phrases(tail))
    else:
        pieces.extend(_split_technology_phrases(cleaned))
    kept: list[str] = []
    for phrase in pieces:
        compact = phrase.strip()
        if not compact:
            continue
        if len(compact) > _MAX_SCORING_PHRASE_CHARS:
            continue
        kept.append(compact)
    return tuple(kept)
