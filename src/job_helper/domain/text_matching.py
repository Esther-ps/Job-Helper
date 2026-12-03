"""Comparación de texto: palabra completa, sin mayúsculas ni tildes."""

from __future__ import annotations

import re
import unicodedata


def normalize_text(value: str) -> str:
    decomposed = unicodedata.normalize("NFD", value)
    without_marks = "".join(
        char for char in decomposed if unicodedata.category(char) != "Mn"
    )
    return without_marks.casefold()


def _tokenize(value: str) -> list[str]:
    return re.findall(r"[\w]+", normalize_text(value), flags=re.UNICODE)


def contains_whole_phrase(haystack: str, phrase: str) -> bool:
    cleaned = phrase.strip()
    if not cleaned:
        return False
    phrase_words = normalize_text(cleaned).split()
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
