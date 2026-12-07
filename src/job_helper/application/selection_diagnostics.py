"""Diagnóstico de recogida y puntuación para la selección diaria."""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field

from job_helper.domain.job_detail_discard import discard_reason_label
from job_helper.domain.offer_fit import OfferFit


@dataclass(frozen=True, slots=True)
class DetailDiscardEntry:
    """Solo id de oferta y motivo técnico (sin título ni empresa)."""

    linkedin_id: str
    reason: str


@dataclass(frozen=True, slots=True)
class CollectionDiagnostics:
    cards_identified: int
    skipped_already_scored: int
    skipped_excluded_criteria: int
    excluded_on_card: int
    incomplete_detail: int
    excluded_after_enrich: int
    collected: int
    detail_discards: tuple[DetailDiscardEntry, ...] = ()


@dataclass(frozen=True, slots=True)
class ScoringDiagnostics:
    scored: int
    max_score: int | None
    min_score: int | None
    average_score: float | None
    below_threshold: int
    selected: int
    rescored_from_store: int = 0


@dataclass(frozen=True, slots=True)
class SelectionDiagnostics:
    collection: CollectionDiagnostics
    scoring: ScoringDiagnostics


@dataclass
class CollectionDiagnosticsBuilder:
    identified_ids: set[str] = field(default_factory=set)
    skipped_already_scored: int = 0
    skipped_excluded_criteria: int = 0
    excluded_on_card: int = 0
    incomplete_detail: int = 0
    excluded_after_enrich: int = 0
    collected: int = 0
    detail_discards: list[DetailDiscardEntry] = field(default_factory=list)

    def note_incomplete_detail(self, linkedin_id: str, *, reason: str) -> None:
        self.incomplete_detail += 1
        self.detail_discards.append(
            DetailDiscardEntry(linkedin_id=linkedin_id, reason=reason)
        )

    def note_listed_cards(self, cards: tuple) -> None:
        for card in cards:
            self.identified_ids.add(card.linkedin_id)

    def build(self) -> CollectionDiagnostics:
        return CollectionDiagnostics(
            cards_identified=len(self.identified_ids),
            skipped_already_scored=self.skipped_already_scored,
            skipped_excluded_criteria=self.skipped_excluded_criteria,
            excluded_on_card=self.excluded_on_card,
            incomplete_detail=self.incomplete_detail,
            excluded_after_enrich=self.excluded_after_enrich,
            collected=self.collected,
            detail_discards=tuple(self.detail_discards),
        )


def empty_collection_diagnostics() -> CollectionDiagnostics:
    return CollectionDiagnostics(0, 0, 0, 0, 0, 0, 0)


def empty_scoring_diagnostics() -> ScoringDiagnostics:
    return ScoringDiagnostics(0, None, None, None, 0, 0, 0)


def empty_selection_diagnostics() -> SelectionDiagnostics:
    return SelectionDiagnostics(
        collection=empty_collection_diagnostics(),
        scoring=empty_scoring_diagnostics(),
    )


def build_scoring_diagnostics(
    batch: tuple[OfferFit, ...],
    *,
    fit_threshold: int,
    selected_count: int,
) -> ScoringDiagnostics:
    if not batch:
        return ScoringDiagnostics(0, None, None, None, 0, selected_count, 0)
    scores = [fit.score for fit in batch]
    below = sum(1 for score in scores if score < fit_threshold)
    return ScoringDiagnostics(
        scored=len(batch),
        max_score=max(scores),
        min_score=min(scores),
        average_score=statistics.mean(scores),
        below_threshold=below,
        selected=selected_count,
        rescored_from_store=0,
    )


def resolve_empty_message(
    diagnostics: SelectionDiagnostics,
    *,
    fit_threshold: int,
) -> str:
    """Mensaje cuando la shortlist está vacía, según el motivo real."""
    collection = diagnostics.collection
    scoring = diagnostics.scoring

    if scoring.scored > 0:
        assert scoring.max_score is not None
        return (
            f"Se evaluaron {scoring.scored} ofertas; la mayor puntuación fue "
            f"{scoring.max_score} (umbral {fit_threshold})."
        )

    if collection.collected > 0:
        return (
            "Se recogieron ofertas de LinkedIn, pero ninguna llegó a puntuarse "
            "en esta ejecución."
        )

    if collection.cards_identified == 0:
        return (
            "No se identificó ninguna oferta en los listados de búsqueda "
            "(revisa sesión, criterios o el extractor del listado)."
        )

    if collection.collected == 0:
        fragments: list[str] = []
        if collection.skipped_already_scored:
            fragments.append(f"{collection.skipped_already_scored} ya puntuadas antes")
        if collection.skipped_excluded_criteria:
            fragments.append(
                f"{collection.skipped_excluded_criteria} excluidas por criterios"
            )
        excluded = collection.excluded_on_card + collection.excluded_after_enrich
        if excluded:
            fragments.append(f"{excluded} descartadas por exclusiones")
        if collection.incomplete_detail:
            if collection.detail_discards:
                reason_bits = [
                    f"{entry.linkedin_id}: {discard_reason_label(entry.reason)}"
                    for entry in collection.detail_discards
                ]
                summary = "; ".join(reason_bits)
                fragments.append(
                    f"{collection.incomplete_detail} fichas no puntables ({summary})"
                )
            else:
                fragments.append(
                    f"{collection.incomplete_detail} con ficha ilegible "
                    "o sin descripción"
                )
        detail = "; ".join(fragments) if fragments else "ninguna superó la recogida"
        return (
            f"Se identificaron {collection.cards_identified} ofertas, pero no se "
            f"recogió ninguna para puntuar ({detail})."
        )

    return f"Ninguna oferta alcanza el umbral mínimo de encaje ({fit_threshold})."


def outcome_headline(diagnostics: SelectionDiagnostics) -> str:
    scoring = diagnostics.scoring
    collection = diagnostics.collection
    if scoring.selected > 0:
        return "Ofertas seleccionadas por encima del umbral."
    if scoring.scored > 0:
        return "Ofertas puntuadas, pero ninguna superó el umbral mínimo."
    if collection.collected > 0:
        return "Recogida sin puntuación utilizable."
    if collection.cards_identified > 0:
        return "Listados con ofertas, pero sin recogida puntuable."
    return "Sin ofertas identificadas en los listados."
