"""Listado de tarjetas desde el DOM de LinkedIn."""

from __future__ import annotations

from dataclasses import dataclass, field

from job_helper.infrastructure.browser.linkedin_list_cards import (
    collect_job_cards_from_page,
)


@dataclass
class _LinkDouble:
    href: str
    text: str

    def get_attribute(self, name: str) -> str | None:
        if name == "href":
            return self.href
        return None

    def inner_text(self, *, timeout: int = 0) -> str:
        del timeout
        return self.text


@dataclass
class _LinksDouble:
    items: list[_LinkDouble]

    def count(self) -> int:
        return len(self.items)

    def nth(self, index: int) -> _LinkDouble:
        return self.items[index]


@dataclass
class _PageDouble:
    links: _LinksDouble
    evaluate_calls: int = 0

    def locator(self, selector: str) -> _LinksDouble:
        del selector
        return self.links

    def evaluate(self, script: str, arg: str) -> None:
        del script, arg
        self.evaluate_calls += 1


def test_collect_job_cards_from_page_deduplicates_links() -> None:
    page = _PageDouble(
        links=_LinksDouble(
            items=[
                _LinkDouble(
                    href="/jobs/view/111?ref=search",
                    text="Backend Developer",
                ),
                _LinkDouble(
                    href="https://www.linkedin.com/jobs/view/111/",
                    text="Duplicado",
                ),
                _LinkDouble(
                    href="/jobs/view/222",
                    text="Junior Python",
                ),
            ],
        ),
    )
    cards = collect_job_cards_from_page(
        page,
        sleeper=lambda _seconds: None,
        list_passes=1,
    )
    assert [card.linkedin_id for card in cards] == ["111", "222"]
    assert cards[0].title == "Backend Developer"