"""Comparación de texto: palabra completa, sin mayúsculas ni tildes."""

from __future__ import annotations

import re
import unicodedata

_TOKEN_RE = re.compile(r"(?:\.[\w]+|[\w]+(?:\+\+|#)?)", flags=re.UNICODE)


def normalize_text(value: str) -> str:
    decomposed = unicodedata.normalize("NFD", value)
    without_marks = "".join(
        char for char in decomposed if unicodedata.category(char) != "Mn"
    )
    return without_marks.casefold()


def _tokenize(value: str) -> list[str]:
    return _TOKEN_RE.findall(normalize_text(value))


def contains_whole_phrase(haystack: str, phrase: str) -> bool:
    cleaned = phrase.strip()
    if not cleaned:
        return False
    normalized_phrase = normalize_text(cleaned)
    phrase_words = (
        normalized_phrase.split()
        if " " in normalized_phrase
        else _tokenize(cleaned) or [normalized_phrase]
    )
    if not phrase_words:
        return False
    hay_words = _tokenize(haystack)
    if len(phrase_words) == 1:
        return phrase_words[0] in hay_words
    phrase_len = len(phrase_words)
    for index in range(len(hay_words) - phrase_len + 1):
        if hay_words[index : index + phrase_len] == phrase_words:
            return True
    return False


def normalized_equals(left: str, right: str) -> bool:
    return normalize_text(left.strip()) == normalize_text(right.strip())
