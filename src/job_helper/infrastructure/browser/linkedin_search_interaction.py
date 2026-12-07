"""Búsqueda en LinkedIn Jobs con teclado, scroll y pausas largas."""

from __future__ import annotations

import random
from collections.abc import Callable
from typing import Any
from urllib.parse import quote, urlencode

from job_helper.application.browser_session import BrowserSessionError
from job_helper.application.run_brake import RunBrake
from job_helper.domain.criteria import SearchCriteria
from job_helper.domain.human_pacer import (
    search_browse_min_steps,
    search_browse_step_delay,
    typing_char_delay,
)
from job_helper.domain.job_offer import WorkModality
from job_helper.domain.search_url import build_linkedin_search_url

JOBS_HOME_URL = "https://www.linkedin.com/jobs/"
_NAVIGATION_TIMEOUT_MS = 60_000

_KEYWORD_SELECTORS = (
    "input#job-search-bar-keywords",
    "input.jobs-search-box__text-input",
    'input[aria-label*="Search by title"]',
    'input[aria-label*="Buscar por cargo"]',
    'input[placeholder*="Search"]',
    'input[placeholder*="Buscar"]',
)

_LOCATION_SELECTORS = (
    "input#job-search-bar-location",
    "input.jobs-search-box__location-input",
    'input[aria-label*="Location"]',
    'input[aria-label*="Ubicación"]',
)

_LISTING_HINT_SELECTORS = (
    "div.scaffold-layout__list",
    "ul.jobs-search__results-list",
    "motion.div[data-testid='jobs-search-results-list']",
    "main",
)


def _page_locator(page: Any, selector: str) -> Any:
    locator = getattr(page, "locator", None)
    if not callable(locator):
        raise BrowserSessionError(
            message="La página del navegador no admite localizadores.",
        )
    return locator(selector)


def _first_visible(page: Any, selectors: tuple[str, ...]) -> Any | None:
    for selector in selectors:
        try:
            target = _page_locator(page, selector).first
            if target.is_visible():
                return target
        except Exception:
            continue
    return None


def _type_human(
    target: Any,
    text: str,
    *,
    sleeper: Callable[[float], None],
    char_delay: Callable[[], float],
) -> None:
    try:
        target.click(timeout=5_000)
        target.fill("")
    except Exception:
        pass
    delay = char_delay
    type_method = getattr(target, "type", None)
    if callable(type_method):
        for char in text:
            type_method(char, delay=int(delay() * 1_000))
        return
    press = getattr(target, "press_sequentially", None)
    if callable(press):
        press(text, delay=int(delay() * 1_000))
        return
    fill = getattr(target, "fill", None)
    if callable(fill):
        fill(text)
        return
    raise BrowserSessionError(message="No se pudo escribir en el buscador.")


def _wait_for_listing(page: Any) -> None:
    wait_for = getattr(page, "wait_for_selector", None)
    if not callable(wait_for):
        return
    last_error: Exception | None = None
    for selector in _LISTING_HINT_SELECTORS:
        try:
            wait_for(selector, state="visible", timeout=20_000)
            return
        except Exception as exc:
            last_error = exc
    if last_error is not None:
        wait_for("body", state="attached", timeout=5_000)


def _scroll_page(page: Any, *, pixels: int) -> None:
    evaluate = getattr(page, "evaluate", None)
    if not callable(evaluate):
        return
    evaluate(f"window.scrollBy(0, {pixels})")


def _apply_filters_via_url(page: Any, search: SearchCriteria) -> None:
    """Modalidad y antigüedad via parámetros de URL tras la búsqueda por texto."""
    params: list[tuple[str, str]] = []
    _MODALITY_FILTER = {
        WorkModality.ONSITE: "1",
        WorkModality.REMOTE: "2",
        WorkModality.HYBRID: "3",
    }
    modality_codes = [
        code
        for modality in search.modalities
        if (code := _MODALITY_FILTER.get(modality)) is not None
    ]
    if modality_codes:
        params.append(("f_WT", ",".join(modality_codes)))
    if search.posted_within:
        key, sep, value = search.posted_within.partition("=")
        if sep:
            params.append((key, value))
        else:
            params.append(("f_TPR", search.posted_within))
    if not params:
        return
    current = str(getattr(page, "url", ""))
    if "?" in current:
        filtered = f"{current}&{urlencode(params, quote_via=quote)}"
    else:
        filtered = f"{current}?{urlencode(params, quote_via=quote)}"
    goto = getattr(page, "goto", None)
    if callable(goto):
        goto(filtered, wait_until="load", timeout=_NAVIGATION_TIMEOUT_MS)


def perform_interactive_jobs_search(
    page: Any,
    search: SearchCriteria,
    *,
    brake: RunBrake,
    sleeper: Callable[[float], None],
    observe: Callable[[], None],
    char_delay: Callable[[], float] = typing_char_delay,
    browse_step: Callable[[], float] = search_browse_step_delay,
    browse_min_steps: int | None = None,
) -> None:
    """Abre Jobs, escribe criterios, aplica filtros y explora el listado con scroll."""
    brake.require_active()
    goto = getattr(page, "goto", None)
    if not callable(goto):
        raise BrowserSessionError(
            message="La página del navegador no admite navegación."
        )

    keywords = " ".join(search.roles).strip()
    location = ", ".join(search.locations).strip()
    if not keywords:
        raise BrowserSessionError(message="La búsqueda no tiene palabras clave.")

    try:
        goto(JOBS_HOME_URL, wait_until="load", timeout=_NAVIGATION_TIMEOUT_MS)
    except Exception as cause:
        raise BrowserSessionError(
            message="No se pudo cargar la página de empleo de LinkedIn.",
        ) from cause
    observe()
    sleeper(browse_step())

    keyword_input = _first_visible(page, _KEYWORD_SELECTORS)
    if keyword_input is None:
        goto(
            build_linkedin_search_url(search),
            wait_until="load",
            timeout=_NAVIGATION_TIMEOUT_MS,
        )
        observe()
    else:
        _type_human(keyword_input, keywords, sleeper=sleeper, char_delay=char_delay)
        if location:
            location_input = _first_visible(page, _LOCATION_SELECTORS)
            if location_input is not None:
                sleeper(random.uniform(0.4, 1.2))
                _type_human(
                    location_input,
                    location,
                    sleeper=sleeper,
                    char_delay=char_delay,
                )
        sleeper(random.uniform(0.5, 1.5))
        keyboard = getattr(page, "keyboard", None)
        press = getattr(keyboard, "press", None) if keyboard is not None else None
        if callable(press):
            press("Enter")
        else:
            goto(
                build_linkedin_search_url(search),
                wait_until="load",
                timeout=_NAVIGATION_TIMEOUT_MS,
            )
        observe()
        sleeper(browse_step())
        _apply_filters_via_url(page, search)
        observe()

    _wait_for_listing(page)
    observe()

    steps = (
        browse_min_steps if browse_min_steps is not None else search_browse_min_steps()
    )
    for _ in range(steps):
        brake.require_active()
        _scroll_page(page, pixels=random.randint(280, 720))
        observe()
        sleeper(browse_step())
