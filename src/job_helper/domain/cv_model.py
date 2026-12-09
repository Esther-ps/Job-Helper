"""Parseo del currículum modelo Markdown local."""

from __future__ import annotations

import re

from job_helper.domain.adapted_cv import CvModelIdentity, ParsedCvModel
from job_helper.domain.cover_letter_prompt_sanitizer import (
    sanitize_text_for_cover_letter_prompt,
)

_CONTACT_HEADING = re.compile(
    r"^##\s+(contacto|contact)\s*$",
    re.IGNORECASE,
)
_SECTION_HEADING = re.compile(r"^##\s+")
_H1_NAME = re.compile(r"^#\s+(?!#)")


def parse_cv_model(text: str) -> ParsedCvModel:
    cleaned = text.replace("\r\n", "\n").strip()
    if not cleaned:
        return ParsedCvModel(
            identity=CvModelIdentity(full_name="", contact_lines=()),
            body_markdown="",
            body_for_prompt="",
            outline_for_prompt="",
        )
    lines = cleaned.splitlines()
    full_name = _extract_name(lines)
    contact_lines, body_lines = _split_contact(lines)
    body_markdown = "\n".join(body_lines).strip()
    without_contact = _body_without_contact_section(body_markdown)
    without_identity = _body_without_h1(without_contact)
    body_for_prompt = sanitize_text_for_cover_letter_prompt(without_identity)
    outline_for_prompt = sanitize_text_for_cover_letter_prompt(
        _section_outline(without_identity),
    )
    return ParsedCvModel(
        identity=CvModelIdentity(
            full_name=full_name,
            contact_lines=tuple(contact_lines),
        ),
        body_markdown=body_markdown,
        body_for_prompt=body_for_prompt,
        outline_for_prompt=outline_for_prompt,
    )


def _extract_name(lines: list[str]) -> str:
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("# ") and not stripped.startswith("## "):
            return stripped[2:].strip()
    return ""


def _split_contact(lines: list[str]) -> tuple[list[str], list[str]]:
    contact: list[str] = []
    body: list[str] = []
    in_contact = False
    for line in lines:
        if _CONTACT_HEADING.match(line.strip()):
            in_contact = True
            continue
        if in_contact and _SECTION_HEADING.match(line.strip()):
            in_contact = False
            body.append(line)
            continue
        if in_contact:
            if line.strip():
                contact.append(line.strip())
            continue
        body.append(line)
    return contact, body


def _body_without_contact_section(body_markdown: str) -> str:
    if not body_markdown:
        return ""
    lines = body_markdown.splitlines()
    kept: list[str] = []
    skip = False
    for line in lines:
        if _CONTACT_HEADING.match(line.strip()):
            skip = True
            continue
        if skip and _SECTION_HEADING.match(line.strip()):
            skip = False
        if skip:
            continue
        kept.append(line)
    return "\n".join(kept).strip()


def _body_without_h1(body_markdown: str) -> str:
    if not body_markdown:
        return ""
    lines = body_markdown.splitlines()
    kept: list[str] = []
    for line in lines:
        if _H1_NAME.match(line.strip()):
            continue
        kept.append(line)
    return "\n".join(kept).strip()


def _section_outline(body_without_identity: str) -> str:
    if not body_without_identity:
        return ""
    headings = [
        line.strip()
        for line in body_without_identity.splitlines()
        if line.strip().startswith("## ")
    ]
    return "\n".join(headings)
