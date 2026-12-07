"""Tecnologías del perfil (sección Stack), sin palabras irrelevantes del resto."""

from __future__ import annotations

import re
from dataclasses import dataclass

from job_helper.domain.profile_markup import (
    is_declarative_domain_label,
    strip_inline_code,
)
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
_KNOWN_SUBSECTIONS = frozenset({_MASTERED_TITLE, _LEARNING_TITLE})

_STACK_INTRO_MAP = re.compile(
    r"([\w\sáéíóúñÁÉÍÓÚÑ/+-]+?)\s*\(([^)]+)\)\s+en\s+"
    r"[«\"](Dominado|En aprendizaje)[»\"]",
    flags=re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class StackTechnologies:
    """Frases de tecnología declaradas bajo Stack."""

    mastered: tuple[str, ...]
    learning: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class StackDomain:
    """Competencias agrupadas por ámbito profesional."""

    name: str
    mastered: tuple[str, ...]
    learning: tuple[str, ...]


def parse_stack_domains_for_scoring(profile_text: str) -> tuple[StackDomain, ...]:
    """Ámbitos con competencias dominadas y en aprendizaje para encaje técnico."""
    stack_body = _major_section_body(profile_text, "Stack")
    if stack_body is None:
        return ()
    intro, structural = _split_stack_intro(stack_body)
    intro_map = _parse_intro_domain_map(intro)
    scoped = _parse_named_domains(structural)
    if scoped:
        return scoped
    mastered = _refine_scoring_phrases(_subsection_phrases(structural, _MASTERED_TITLE))
    learning = _refine_scoring_phrases(_subsection_phrases(structural, _LEARNING_TITLE))
    if intro_map:
        domains: list[StackDomain] = []
        for label, subsection in intro_map:
            if subsection == _MASTERED_TITLE:
                domains.append(StackDomain(name=label, mastered=mastered, learning=()))
            else:
                domains.append(StackDomain(name=label, mastered=(), learning=learning))
        return tuple(domains)
    if not mastered and not learning:
        return ()
    return (StackDomain(name="", mastered=mastered, learning=learning),)


def parse_tech_stack_for_scoring(profile_text: str) -> StackTechnologies:
    """Compatibilidad: une todos los ámbitos (preferir dominios en puntuación)."""
    domains = parse_stack_domains_for_scoring(profile_text)
    if not domains:
        return StackTechnologies(mastered=(), learning=())
    mastered: list[str] = []
    learning: list[str] = []
    for domain in domains:
        mastered.extend(domain.mastered)
        learning.extend(domain.learning)
    return StackTechnologies(mastered=tuple(mastered), learning=tuple(learning))


def parse_stack_technologies(profile_text: str) -> StackTechnologies:
    """Extrae tecnologías dominadas y en aprendizaje de la sección ## Stack."""
    stack_body = _major_section_body(profile_text, "Stack")
    if stack_body is None:
        return StackTechnologies(mastered=(), learning=())
    _, structural = _split_stack_intro(stack_body)
    return StackTechnologies(
        mastered=_subsection_phrases(structural, _MASTERED_TITLE),
        learning=_subsection_phrases(structural, _LEARNING_TITLE),
    )


def _split_stack_intro(stack_body: str) -> tuple[str, str]:
    first_heading = _SUBSECTION.search(stack_body)
    if first_heading is None:
        return stack_body.strip(), ""
    intro = stack_body[: first_heading.start()].strip()
    structural = stack_body[first_heading.start() :].strip()
    return intro, structural


def _parse_intro_domain_map(intro: str) -> list[tuple[str, str]]:
    sanitized = strip_inline_code(intro)
    ordered: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for match in _STACK_INTRO_MAP.finditer(sanitized):
        label = match.group(1).strip()
        level_in_paren = match.group(2).strip()
        subsection = normalize_text(match.group(3))
        if not label or not is_declarative_domain_label(label):
            continue
        if not level_in_paren:
            continue
        key = (label, subsection)
        if key in seen:
            continue
        seen.add(key)
        ordered.append(key)
    return ordered


def _parse_named_domains(structural: str) -> tuple[StackDomain, ...]:
    matches = list(_SUBSECTION.finditer(structural))
    if not matches:
        return ()
    domains: list[StackDomain] = []
    for index, match in enumerate(matches):
        heading = normalize_text(match.group(1))
        if heading in _KNOWN_SUBSECTIONS:
            continue
        start = match.end()
        end = (
            matches[index + 1].start() if index + 1 < len(matches) else len(structural)
        )
        body = structural[start:end]
        mastered = _refine_scoring_phrases(_subsection_phrases(body, _MASTERED_TITLE))
        learning = _refine_scoring_phrases(_subsection_phrases(body, _LEARNING_TITLE))
        if not mastered and not learning:
            bullet_phrases = _refine_scoring_phrases(_split_technology_phrases(body))
            if bullet_phrases:
                learning = bullet_phrases
        if mastered or learning:
            domains.append(
                StackDomain(
                    name=match.group(1).strip(),
                    mastered=mastered,
                    learning=learning,
                )
            )
    return tuple(domains)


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
    """Con viñetas, solo esas líneas (sin títulos de categoría sueltos)."""
    lines = body.splitlines()
    bullet_lines = [line for line in lines if _BULLET_PREFIX.match(line.strip())]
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
