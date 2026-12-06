"""Interacción con la ficha de empleo en LinkedIn."""

from __future__ import annotations

from dataclasses import dataclass, field

from job_helper.infrastructure.browser.linkedin_job_detail_interaction import (
    prepare_job_detail_page,
    read_description_from_page,
)


@dataclass
class _LocatorDouble:
    visible: bool = True
    text: str = ""
    clicks: int = 0

    @property
    def first(self) -> _LocatorDouble:
        return self

    def is_visible(self, *, timeout: int = 0) -> bool:
        del timeout
        return self.visible

    def click(self, *, timeout: int = 0) -> None:
        del timeout
        self.clicks += 1

    def inner_text(self, *, timeout: int = 0) -> str:
        del timeout
        return self.text


@dataclass
class _PageDouble:
    locators: dict[str, _LocatorDouble] = field(default_factory=dict)
    waits: list[str] = field(default_factory=list)
    sleeps: list[float] = field(default_factory=list)

    def locator(self, selector: str) -> _LocatorDouble:
        return self.locators.get(selector, _LocatorDouble(visible=False))

    def wait_for_selector(self, selector: str, *, state: str, timeout: int) -> None:
        del state, timeout
        self.waits.append(selector)


def test_read_description_from_page_returns_visible_text() -> None:
    description = (
        "Stack Python y APIs REST. Trabajo híbrido en Madrid con equipo ágil."
    )
    page = _PageDouble(
        locators={
            ".jobs-description__content": _LocatorDouble(text=description),
        },
    )
    assert read_description_from_page(page) == description


def test_prepare_job_detail_page_clicks_show_more_footer() -> None:
    footer = _LocatorDouble()
    page = _PageDouble(
        locators={
            ".jobs-description__content": _LocatorDouble(),
            "button.jobs-description__footer-button": footer,
        },
    )

    def sleeper(seconds: float) -> None:
        page.sleeps.append(seconds)

    prepare_job_detail_page(page, sleeper=sleeper, between_steps=lambda: 0.0)
    assert footer.clicks >= 1
    assert any(
        selector in page.waits
        for selector in (
            ".show-more-less-html__markup",
            ".jobs-description__content",
        )
    )
