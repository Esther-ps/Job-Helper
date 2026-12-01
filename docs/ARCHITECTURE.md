# Mapa de capas

job-helper runs on the developer's Windows machine. Python application code lives under `src/job_helper/`. Docker is reserved for Ollama in a later issue. This document is the single source of truth for where files belong.

## Mapa de capas

| Rol | Ruta o glob | Notas |
| --- | --- | --- |
| Presentación | `notebooks/*.ipynb` | Jupyter UI; calls `composition.py` only |
| Aplicación | `src/job_helper/application/**` | Use cases; ports `OfferSource`, `OfferScorer`, `ProfileSummarizer` |
| Dominio | `src/job_helper/domain/**` | `JobOffer`, filters, deduplication, `VolumeBudget`, `HumanPacer` |
| Infraestructura | `src/job_helper/infrastructure/**` | Subpackages `browser/`, `ai/`, `storage/` |
| Shared | — | Not used in v1 |
| Platform | — | Playwright runtime (installed dep), not source |
| Raíz de composición | `src/job_helper/composition.py` | Wires adapters to use cases |
| Pruebas | `tests/**` | pytest |

## Módulos

- Un módulo lógico: `job_helper` (daily ranking and later job-search features).
- API pública: import `job_helper` and entry `job_helper.composition`.

## Recorte v1 (producto)

- Daily shortlist of 0–5 LinkedIn offers matching profile; at most 20 candidates read per run.
- Input in early issues: files under `data/` (not committed).
- LangChain and LangGraph only inside `infrastructure/ai/` when added.
- Issue #2 (bootstrap): empty layer folders, no browser/CDP code, no HumanPacer logic.

## Framework

| Ruta impuesta | Rol | Restricción |
| --- | --- | --- |
| `pyproject.toml` | Build | uv, Python 3.13 |
| `playwright` (dependency) | Platform | Used later from `infrastructure/browser/` only |
| `jupyter` (dependency) | Presentation tooling | Notebooks only |

## Intensidad y organización

- Intensidad: `job_helper`: completa (domain, application, infrastructure split).
- Organización: por capa bajo `src/job_helper/`.
- Nombres: snake_case modules; PascalCase types when they exist.
- Unidades: one use case per module when implemented.

## Estilo de los casos de uso

Funciones o clases fábrica en `application/`; style fixed when first use case lands.

## Errores de dominio

- Entrega: excepciones Python (default).
- Catálogo: `domain/` when business rules exist.
- Fuera del dominio: logs and notebook messages in presentation.

## Verificación de fronteras

- Herramienta: **Ruff** (lint + import hygiene baseline).
- Comando: `uv run ruff check`

Layer import rules (manual review until a dedicated checker is added):

- `domain` must not import `application`, `infrastructure`, or `playwright`.
- `application` must not import `infrastructure` implementations (only port protocols).
- `infrastructure/ai` is the only place for LangChain/LangGraph imports (future).
- `notebooks` must not import `infrastructure` directly; use `composition.py`.

## Excepciones y decisiones

| Fecha | Regla | Decisión | Motivo |
| --- | --- | --- | --- |
| 2026-12-01 | LangGraph location | Only `infrastructure/ai/` | Keeps domain and application free of LLM frameworks |
| 2026-12-01 | Bootstrap issue | `browser/` folders empty | CDP/LinkedIn in a later issue |