"""Extracción del detalle de una oferta desde HTML por encabezados visibles."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Final, Literal

from job_helper.domain.model import DomainModel
from job_helper.domain.text_matching import contains_whole_phrase, normalize_text

CompanyTrustSignal = Literal[
    "verified_page",
    "employee_count",
    "company_age",
    "recruitment_agency_or_consultancy",
    "repost",
]

_DESCRIPTION_HEADINGS: Final = (
    normalize_text("Descripción"),
    normalize_text("Acerca del empleo"),
    normalize_text("About the job"),
)
_DESCRIPTION_HEADING_SET: Final = frozenset(_DESCRIPTION_HEADINGS)
_HIRING_TEAM_HEADING: Final = normalize_text("Conoce al equipo de contratación")

_WHITESPACE_RE: Final = re.compile(r"\s+")

_NUMBER: Final = r"\d+(?:[.,]\d{3})*"
_EMPLOYEES_RE: Final = re.compile(
    rf"(?<!\w)({_NUMBER})(?:\s*[-–]\s*({_NUMBER}))?\s+empleados(?!\w)",
    re.IGNORECASE,
)
_COMPANY_AGE_RE: Final = re.compile(
    r"(?<!\w)fundada\s+en\s+\d{4}(?!\d)",
    re.IGNORECASE,
)
_VERIFIED_TERMS: Final = ("verificada", "verified")
_AGENCY_TERMS: Final = ("agencia de selección", "consultora")
_REPOST_TERMS: Final = ("republicada", "reposted")

_HEADING_TAGS: Final = frozenset({"h1", "h2", "h3", "h4", "h5", "h6"})
_HIDDEN_TAGS: Final = frozenset({"script", "style", "noscript"})
_VOID_TAGS: Final = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "command",
        "embed",
        "hr",
        "img",
        "input",
        "keygen",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)
_BLOCK_TAGS: Final = frozenset(
    {
        "address",
        "article",
        "aside",
        "blockquote",
        "body",
        "br",
        "caption",
        "center",
        "dd",
        "details",
        "dialog",
        "dir",
        "div",
        "dl",
        "dt",
        "fieldset",
        "figcaption",
        "figure",
        "footer",
        "form",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "head",
        "header",
        "hgroup",
        "hr",
        "html",
        "legend",
        "li",
        "main",
        "menu",
        "nav",
        "ol",
        "p",
        "pre",
        "section",
        "summary",
        "table",
        "tbody",
        "td",
        "tfoot",
        "th",
        "thead",
        "tr",
        "ul",
    }
)


class OfferDetail(DomainModel):
    """Campos derivados del detalle: descripción, contacto, señales y tamaño."""

    description: str | None = None
    hiring_contact: str | None = None
    company_trust_signals: tuple[CompanyTrustSignal, ...] = ()
    company_size: tuple[int, int] | None = None


def extract_offer_detail(html: str) -> OfferDetail:
    """Extrae descripción y contacto por encabezados visibles del HTML."""
    builder = _TreeBuilder()
    builder.feed(html or "")
    builder.close()

    units = _collect_units(builder.root)
    signals, size = _trust_signals_and_size(_outside_text(units))
    return OfferDetail(
        description=_description_text(units),
        hiring_contact=_section_text(units, _HIRING_TEAM_HEADING),
        company_trust_signals=signals,
        company_size=size,
    )


@dataclass
class _Node:
    tag: str
    attrs: dict[str, str | None]
    parent: _Node | None
    children: list[_Node | _Text] = field(default_factory=list)


@dataclass
class _Text:
    text: str


@dataclass
class _Unit:
    text: str
    is_heading: bool


class _TreeBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Node(tag="#root", attrs={}, parent=None)
        self._stack: list[_Node] = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        node = _Node(
            tag=tag,
            attrs={name.lower(): value for name, value in attrs},
            parent=self._stack[-1],
        )
        if tag in _VOID_TAGS:
            self._stack[-1].children.append(node)
            return
        if tag == "li":
            while self._stack[-1].tag == "li":
                self._stack.pop()
        elif tag == "p":
            while self._stack[-1].tag == "p":
                self._stack.pop()
        if tag in _BLOCK_TAGS and self._stack[-1].tag == "p":
            self._stack.pop()
        node.parent = self._stack[-1]
        self._stack[-1].children.append(node)
        self._stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in _VOID_TAGS:
            return
        for index in range(len(self._stack) - 1, 0, -1):
            if self._stack[index].tag == tag:
                del self._stack[index:]
                return

    def handle_data(self, data: str) -> None:
        if data:
            self._stack[-1].children.append(_Text(text=data))


def _is_hidden(node: _Node) -> bool:
    if node.tag in _HIDDEN_TAGS:
        return True
    attrs = node.attrs
    if "hidden" in attrs:
        return True
    aria_hidden = (attrs.get("aria-hidden") or "").strip().lower()
    if "aria-hidden" in attrs and aria_hidden != "false":
        return True
    if (attrs.get("type") or "").lower() == "hidden":
        return True
    return _style_hidden(attrs.get("style") or "")


def _style_hidden(style: str) -> bool:
    for declaration in style.split(";"):
        prop, sep, value = declaration.partition(":")
        if not sep or prop.strip().lower() != "display":
            continue
        if value.strip().lower().split("!", 1)[0].strip() == "none":
            return True
    return False


def _is_heading(node: _Node) -> bool:
    if node.tag in _HEADING_TAGS:
        return True
    role = (node.attrs.get("role") or "").strip().lower()
    return role == "heading"


class _UnitSink:
    def __init__(self) -> None:
        self.units: list[_Unit] = []
        self._pieces: list[str] = []
        self._in_heading = False
        self._active = False

    def add(self, text: str, in_heading: bool) -> None:
        self._pieces.append(text)
        self._in_heading = self._in_heading or in_heading
        self._active = True

    def break_line(self) -> None:
        if not self._active:
            return
        text = _WHITESPACE_RE.sub(" ", "".join(self._pieces)).strip()
        if text:
            self.units.append(_Unit(text=text, is_heading=self._in_heading))
        self._pieces = []
        self._in_heading = False
        self._active = False


def _walk_units(node: _Node | _Text, sink: _UnitSink, in_heading: bool) -> None:
    if isinstance(node, _Text):
        sink.add(node.text, in_heading)
        return
    if _is_hidden(node):
        return
    heading = in_heading or _is_heading(node)
    is_block = node.tag in _BLOCK_TAGS
    if is_block:
        sink.break_line()
    for child in node.children:
        _walk_units(child, sink, heading)
    if is_block:
        sink.break_line()


def _collect_units(root: _Node) -> list[_Unit]:
    sink = _UnitSink()
    _walk_units(root, sink, False)
    sink.break_line()
    return sink.units


def _outside_text(units: list[_Unit]) -> str:
    skipping = False
    kept: list[str] = []
    for unit in units:
        if unit.is_heading:
            normalized = normalize_text(unit.text)
            skipping = (
                normalized in _DESCRIPTION_HEADING_SET
                or normalized == _HIRING_TEAM_HEADING
            )
            if skipping:
                continue
        elif skipping:
            continue
        kept.append(unit.text)
    return " ".join(kept)


def _trust_signals_and_size(
    text: str,
) -> tuple[tuple[CompanyTrustSignal, ...], tuple[int, int] | None]:
    signals: list[CompanyTrustSignal] = []
    if _has_any_term(text, _VERIFIED_TERMS):
        signals.append("verified_page")
    employees = _EMPLOYEES_RE.search(text)
    if employees is not None:
        signals.append("employee_count")
    if _COMPANY_AGE_RE.search(text) is not None:
        signals.append("company_age")
    if _has_any_term(text, _AGENCY_TERMS):
        signals.append("recruitment_agency_or_consultancy")
    if _has_any_term(text, _REPOST_TERMS):
        signals.append("repost")
    size = _employee_range(employees) if employees is not None else None
    return tuple(signals), size


def _has_any_term(text: str, terms: tuple[str, ...]) -> bool:
    return any(contains_whole_phrase(text, term) for term in terms)


def _employee_range(match: re.Match[str]) -> tuple[int, int]:
    low = _to_int(match.group(1))
    high = _to_int(match.group(2)) if match.group(2) is not None else low
    return low, high


def _to_int(value: str) -> int:
    return int(re.sub(r"[.,]", "", value))


def _description_text(units: list[_Unit]) -> str | None:
    """Texto bajo el primer encabezado de descripción reconocido."""
    for heading in _DESCRIPTION_HEADINGS:
        text = _section_text(units, heading)
        if text:
            return text
    return None


def _section_text(units: list[_Unit], heading: str) -> str | None:
    start = next(
        (
            index
            for index, unit in enumerate(units)
            if unit.is_heading and normalize_text(unit.text) == heading
        ),
        None,
    )
    if start is None:
        return None
    body: list[str] = []
    for unit in units[start + 1 :]:
        if unit.is_heading:
            break
        body.append(unit.text)
    if not body:
        return None
    return _WHITESPACE_RE.sub(" ", " ".join(body)).strip() or None
