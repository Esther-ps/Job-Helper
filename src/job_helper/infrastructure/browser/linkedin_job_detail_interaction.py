"""Preparar la ficha de empleo en LinkedIn antes de extraer la descripción."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from job_helper.domain.human_pacer import between_steps_delay

_DESCRIPTION_SELECTORS = (
    ".jobs-description__content",
    ".jobs-description-content__text",
    ".jobs-box__html-content",
    "div.jobs-description",
    "#job-details",
    "article.jobs-description__container",
    "div[data-test-description]",
)

_TITLE_SELECTORS = (
    "h1.job-details-jobs-unified-top-card__job-title",
    "h1.t-24",
    "h2.job-details-jobs-unified-top-card__job-title",
)

_COMPANY_SELECTORS = (
    "a.job-details-jobs-unified-top-card__company-name",
    "span.job-details-jobs-unified-top-card__company-name",
)

_LOCATION_SELECTORS = (
    "span.job-details-jobs-unified-top-card__bullet",
    "span.tvm__text.job-details-jobs-unified-top-card__bullet",
)

_SHOW_MORE_BUTTON_SELECTORS = (
    "button.jobs-description__footer-button",
    "button.show-more-less-html__button",
    "button.artdeco-button--muted",
)

_SHOW_MORE_LABELS = (
    re.compile(r"ver\s+más", re.IGNORECASE),
    re.compile(r"show\s+more", re.IGNORECASE),
    re.compile(r"see\s+more", re.IGNORECASE),
)

_DETAIL_WAIT_MS = 25_000


def _locator(page: Any, selector: str) -> Any:
    locate = getattr(page, "locator", None)
    if not callable(locate):
        return None
    return locate(selector)


def _click_show_more(page: Any) -> bool:
    clicked = False
    for selector in _SHOW_MORE_BUTTON_SELECTORS:
        target = _locator(page, selector)
        if target is None:
            continue
        try:
            first = target.first
            if first.is_visible(timeout=500):
                first.click(timeout=3_000)
                clicked = True
        except Exception:
            continue
    get_by_role = getattr(page, "get_by_role", None)
    if callable(get_by_role):
        for pattern in _SHOW_MORE_LABELS:
            try:
                button = get_by_role("button", name=pattern).first
                if button.is_visible(timeout=500):
                    button.click(timeout=3_000)
                    clicked = True
            except Exception:
                continue
    return clicked


def prepare_job_detail_page(
    page: Any,
    *,
    sleeper: Callable[[float], None],
    between_steps: Callable[[], float] = between_steps_delay,
) -> None:
    """Espera la descripción y despliega el texto completo si hace falta."""
    wait_for = getattr(page, "wait_for_selector", None)
    if callable(wait_for):
        for selector in _DESCRIPTION_SELECTORS:
            try:
                wait_for(selector, state="visible", timeout=_DETAIL_WAIT_MS)
                break
            except Exception:
                continue
    else:
        sleeper(between_steps())

    for _ in range(2):
        if not _click_show_more(page):
            break
        sleeper(between_steps())

    sleeper(between_steps())


def _visible_text(page: Any, selector: str) -> str:
    target = _locator(page, selector)
    if target is None:
        return ""
    try:
        first = target.first
        if not first.is_visible(timeout=1_500):
            return ""
        inner_text = getattr(first, "inner_text", None)
        if callable(inner_text):
            text = inner_text(timeout=5_000)
            return text.strip() if isinstance(text, str) else ""
    except Exception:
        return ""
    return ""


def _text_via_evaluate(page: Any, selector: str) -> str:
    evaluate = getattr(page, "evaluate", None)
    if not callable(evaluate):
        return ""
    try:
        text = evaluate(
            """(sel) => {
                const node = document.querySelector(sel);
                return node ? node.innerText.trim() : '';
            }""",
            selector,
        )
    except Exception:
        return ""
    return text.strip() if isinstance(text, str) else ""


def read_description_from_page(page: Any) -> str:
    """Lee el texto visible de la descripción desde el DOM en vivo."""
    for selector in _DESCRIPTION_SELECTORS:
        text = _visible_text(page, selector)
        if text:
            return text
        text = _text_via_evaluate(page, selector)
        if text:
            return text
    return ""


def read_job_header_from_page(page: Any) -> dict[str, str]:
    """Título, empresa y ubicación visibles en la ficha."""
    header: dict[str, str] = {}
    for selector in _TITLE_SELECTORS:
        title = _visible_text(page, selector) or _text_via_evaluate(page, selector)
        if title:
            header["title"] = title
            break
    for selector in _COMPANY_SELECTORS:
        company = _visible_text(page, selector) or _text_via_evaluate(page, selector)
        if company:
            header["company"] = company
            break
    for selector in _LOCATION_SELECTORS:
        location = _visible_text(page, selector) or _text_via_evaluate(page, selector)
        if location:
            header["location"] = location
            break
    return header