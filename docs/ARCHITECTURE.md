# Mapa de capas

job-helper se ejecuta en el Windows local. El código Python vive bajo `src/job_helper/`. Este documento es la referencia única de dónde va cada fichero.

## Mapa de capas

| Rol | Ruta o glob | Notas |
| --- | --- | --- |
| Presentación | `notebooks/*.ipynb` | Interfaz Jupyter prevista; solo llama a `composition.py` |
| Aplicación | `src/job_helper/application/**` | Puertos `BrowserSession`, `RunBlocker`, `RunLogWriter`, `OfferSource`, `FitModel`, `OfferScoreStore`, `OfferMemory`; `RunBrake`, `build_run_brake`, `collect_offers`, `score_offers`. El llamador de `collect_offers` pasa `seen_ids=score_store.seen_ids()`. `score_offers` no llama a `collect_offers`. Caso de uso previsto: `ProfileSummarizer` |
| Dominio | `src/job_helper/domain/**` | `JobOffer`, `OfferFit`, `Criteria`, exclusiones, deduplicación, `VolumeBudget`, `build_linkedin_search_url`, `human_pacer`, `session_policy`, `risk_signal` |
| Infraestructura | `src/job_helper/infrastructure/**` | `browser/`: `ChromeSession`, `port_lease`, `sleep`, `page_driver`, `offer_page_parse`, `linkedin_offer_source`. `storage/`: `criteria`, `profile`, `run_block`, `run_log`, `file_offer_source`, `offer_score_sqlite`. `ai/`: `groq_fit_model`, `mem0_offer_memory`; LangChain y LangGraph previstos |
| Shared | `src/job_helper/shared/**` | Catálogo de errores transversal |
| Platform | — | Playwright como dependencia; no es código fuente |
| Raíz de composición | `src/job_helper/composition.py` | Marcador; esta entrega no cablea `collect_offers` ni `score_offers` |
| Pruebas | `tests/**` | `tests/domain/`, `tests/application/`, `tests/infrastructure/`; dobles de `FitModel` y `OfferMemory` sin red |
| Plantillas locales | `profile.example.md`, `criteria.example.yaml` | Raíz, fuera de capas. `profile.md` y `criteria.yaml` no se versionan. |

## Módulos

- Un módulo lógico: `job_helper`.
- API pública: `import job_helper` y `job_helper.composition`.

## Recorte v1 (producto)

- Lista diaria de 0–5 ofertas; límites y exclusiones en `criteria.yaml` local.
- Groq puntúa ofertas desde `infrastructure/ai/` (`GroqFitModel`). Mem0 local (`Mem0OfferMemory`) vive en la misma carpeta: Qdrant embebido en `data/mem0-qdrant` e historial `data/mem0-history.db`. SQLite de puntuaciones (`SqliteOfferScoreStore`) vive en `infrastructure/storage/`. LangChain y LangGraph solo en `infrastructure/ai/` cuando se añadan. Qdrant como buscador del producto no está implementado.
- `fit_threshold` va de 0 a 100; el cupo se comprueba antes de navegar y se consume solo tras el éxito.

## Operaciones relevantes

| Operación | Ubicación |
| --- | --- |
| Pausar (`startup_delay`, `between_steps_delay`, `reading_delay`) | `domain/human_pacer.py` |
| Decidir sesión (`decide_session`) | `domain/session_policy.py` |
| Detectar riesgo (`detect_risk`) | `domain/risk_signal.py` |
| Sesión de navegador (`BrowserSession`, `ChromeSession`) | `application/browser_session.py`, `infrastructure/browser/chrome_session.py` |
| Arrendar puerto local | `infrastructure/browser/port_lease.py` |
| Frenar ejecución (`RunBrake`) | `application/run_brake.py` |
| Bloquear ejecución (fichero en `data/`) | `application/run_blocker.py`, `infrastructure/storage/run_block.py` |
| Registrar ejecución (JSONL en `data/`) | `application/run_log_writer.py`, `infrastructure/storage/run_log.py` |
| Listar tarjetas y abrir ficha (`OfferSource`) | `application/offer_source.py`, `application/offer_collection.py` |
| Recoger ofertas (`collect_offers`) | `application/offer_collection.py`. El llamador pasa `seen_ids=score_store.seen_ids()`. `score_offers` no llama a `collect_offers`. `composition.build_app` no cablea el flujo. |
| Construir URL de búsqueda | `domain/search_url.py` |
| Adaptador de LinkedIn | `infrastructure/browser/linkedin_offer_source.py`, `page_driver.py`, `offer_page_parse.py` |
| Importación desde fichero | `infrastructure/storage/file_offer_source.py` |
| Cargar perfil (`load_profile`) | `infrastructure/storage/profile.py` |
| Puntuar ofertas (`score_offers`) | `application/offer_scoring.py` |
| Encaje de oferta (`OfferFit`) | `domain/offer_fit.py` |
| Puerto `FitModel` | `application/fit_model.py` |
| Puerto `OfferScoreStore` | `application/offer_score_store.py` |
| Puerto `OfferMemory` | `application/offer_memory.py` |
| Adaptador Groq | `infrastructure/ai/groq_fit_model.py` |
| Mem0 local | `infrastructure/ai/mem0_offer_memory.py` |
| SQLite de puntuaciones | `infrastructure/storage/offer_score_sqlite.py` |

## Framework

| Ruta impuesta | Rol | Restricción |
| --- | --- | --- |
| `pyproject.toml` | Build | uv, Python 3.13 |
| `playwright` (dependencia) | Platform | Solo `infrastructure/browser/` |
| `jupyter` (dependencia) | Presentación | Solo notebooks |
| `groq`, `mem0ai` (dependencias) | Infraestructura | Solo `infrastructure/ai/` |

## Errores de dominio y técnicos

- Entrega de dominio: excepciones Python (`DomainError` en `job_helper.shared.errors`; reexportadas en `job_helper.domain`).
- Modelos de valor: Pydantic con `DomainModel` (`frozen=True`, `extra="forbid"`) en `domain/model.py`; `VolumeBudget` es inmutable y devuelve copias al consumir cupo. `ensure_search_available` y `ensure_offer_available` comprueban el cupo antes de navegar; `consume_search` y `consume_offer_opened` lo consumen solo tras el éxito. `ExecutionLimits.fit_threshold` va de 0 a 100.
- Carga de criterios: `load_criteria` en `infrastructure/storage/criteria.py`; fallos con `CriteriaLoadError`. Carga de perfil: `load_profile` en `infrastructure/storage/profile.py`; fallos con `ProfileLoadError` (`profile.load`). `ExecutionLimits` exige valores no negativos y rechaza `max_searches`, `max_offers_opened` y `max_profiles_visited` por encima de los topes duros 3/30/3 (no recorta en silencio). Cada búsqueda admite varias `modalities`; `primary_modality` en preferencias orienta la puntuación y no filtra ofertas en `find_exclusion`.
- Puntuación: `OfferFit` valida el rango 0–100 (`offer_fit.invalid`). `score_offers` asigna `seen` o `discarded` según `fit_threshold`, persiste y filtra. Fallo técnico de Groq: `FitModelError`. Fallo técnico de SQLite: `OfferScoreStoreError`. Ambos viven en aplicación, no en el catálogo de dominio.
- Sesión de navegador: `BrowserSessionError` en `application/browser_session.py`; `PortLeaseError` en `infrastructure/browser/port_lease.py` (el adaptador lo convierte). `connect()` libera recursos con `close()` si falla la conexión o la política de sesión.
- Política de sesión: `decide_session` exige cookie `li_at` con valor no vacío y sin caducar cuando recibe el listado completo de cookies.
- Freno: `RunBlockedError`, `RiskDetectedError` y `RunPersistenceError` en `application/run_brake.py` (no entran en el catálogo de dominio).
- Detección de riesgo: marcadores en español e inglés en `domain/risk_signal.py`.

## Verificación de fronteras

- Herramienta: **import-linter** (`[tool.importlinter]` en `pyproject.toml`).
- Comando: `uv run lint-imports`
- Linter y formato: `uv run ruff check`, `uv run ruff format --check`

Contratos:

1. **Capas**: `composition` → `infrastructure` → `application` → `domain` → `shared` (layers).
2. **Independencia**: `browser`, `ai` y `storage` no se importan entre sí.
3. **Sin ecosistema LangChain** (LangChain, LangGraph, LangSmith, etc.) fuera de `infrastructure/ai`.
4. **Sin Groq ni Mem0** fuera de `infrastructure/ai`.
5. **Sin Playwright** fuera de `infrastructure/browser`.
6. **Sin `composition`**: dominio, aplicación e infraestructura no importan la raíz de composición.

## Excepciones y decisiones

| Fecha | Regla | Decisión | Motivo |
| --- | --- | --- | --- |
| 2026-12-01 | LangGraph | Solo `infrastructure/ai/` | Dominio y aplicación sin frameworks LLM |
| 2026-12-01 | Fronteras | `lint-imports` en local | Sin CI todavía |
| 2026-12-03 | `criteria.yaml` | `company_trust_signals` solo en la raíz del fichero | Una sola lista para preferencias y reglas |
| 2026-12-04 | Proveedor de IA | Groq | Puntuación de ofertas en `infrastructure/ai/`; `GROQ_API_KEY` y `GROQ_MODEL` en `.env` |
| 2026-12-04 | Persistencia de puntuaciones | SQLite en `infrastructure/storage/` | `linkedin_id`, estado, puntuación y motivos; sin descripción ni contacto |
| 2026-12-04 | Memoria auxiliar | Mem0 local en `infrastructure/ai/` | Mismos hechos que SQLite; Qdrant embebido en `data/mem0-qdrant`; historial `data/mem0-history.db`; Qdrant como buscador del producto no implementado |