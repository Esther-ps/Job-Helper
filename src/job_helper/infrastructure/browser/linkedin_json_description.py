"""Localizar texto de descripción en árboles JSON (Voyager / hidratación)."""

from __future__ import annotations

import json
import re
from html.parser import HTMLParser

_MIN_DESCRIPTION_CHARS = 40
_MAX_WALK_DEPTH = 64


class _StripHtmlParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._chunks: list[str] = []

    def handle_data(self, data: str) -> None:
        if data.strip():
            self._chunks.append(data.strip())

    def text(self) -> str:
        return "\n".join(self._chunks).strip()


def strip_html_tags(raw: str) -> str:
    parser = _StripHtmlParser()
    parser.feed(raw)
    return parser.text()


def _description_from_mapping(mapping: dict[str, object]) -> str:
    for key in ("jobDescription", "description_text", "description"):
        value = mapping.get(key)
        text = _coerce_description_value(value)
        if text:
            return text
    posting_type = str(mapping.get("$type", "")).lower()
    if "jobposting" in posting_type:
        text = _coerce_description_value(mapping.get("description"))
        if text:
            return text
    return ""


def _coerce_description_value(value: object) -> str:
    if isinstance(value, str):
        text = strip_html_tags(value).strip()
        if len(text) >= _MIN_DESCRIPTION_CHARS:
            return text
        return ""
    if not isinstance(value, dict):
        return ""
    for nested_key in ("text", "rawText"):
        nested = value.get(nested_key)
        if isinstance(nested, str) and len(nested.strip()) >= _MIN_DESCRIPTION_CHARS:
            return strip_html_tags(nested).strip()
    localized = value.get("localized")
    if isinstance(localized, dict):
        nested = localized.get("text")
        if isinstance(nested, str) and len(nested.strip()) >= _MIN_DESCRIPTION_CHARS:
            return strip_html_tags(nested).strip()
    return ""


def description_from_json_tree(
    node: object,
    *,
    depth: int = 0,
) -> str:
    """Devuelve la descripción más larga encontrada en el árbol JSON."""
    if depth > _MAX_WALK_DEPTH:
        return ""
    if isinstance(node, list):
        best = ""
        for item in node:
            text = description_from_json_tree(item, depth=depth + 1)
            if len(text) > len(best):
                best = text
        return best
    if not isinstance(node, dict):
        return ""
    direct = _description_from_mapping(node)
    best = direct
    for value in node.values():
        if isinstance(value, (dict, list)):
            text = description_from_json_tree(value, depth=depth + 1)
            if len(text) > len(best):
                best = text
    return best


_SCRIPT_OR_CODE_BODY = re.compile(
    r"<(?:script|code)(?:\s[^>]*)?>(?P<body>.*?)</(?:script|code)>",
    re.IGNORECASE | re.DOTALL,
)


def description_from_html_script_blobs(html: str) -> str:
    """Busca JSON en ``script`` y ``code`` del HTML serializado."""
    best = ""
    for match in _SCRIPT_OR_CODE_BODY.finditer(html):
        body = match.group("body").strip()
        if len(body) < 24 or body[0] not in "{[":
            continue
        try:
            payload = json.loads(body)
        except json.JSONDecodeError:
            continue
        text = description_from_json_tree(payload)
        if len(text) > len(best):
            best = text
    return best
