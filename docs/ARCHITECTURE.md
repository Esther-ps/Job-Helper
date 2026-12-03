# Mapa de capas

job-helper se ejecuta en el Windows local. El código Python vive bajo `src/job_helper/`. Este documento es la referencia única de dónde va cada fichero.

## Mapa de capas

| Rol | Ruta o glob | Notas |
| --- | --- | --- |
| Presentación | `notebooks/*.ipynb` | Interfaz Jupyter prevista; solo llama a `composition.py` |
| Aplicación | `src/job_helper/application/**` | Puertos `BrowserSession`, `RunBlocker`, `RunLogWriter`; `RunBrake` y `build_run_brake`. Casos de uso previstos: `OfferSource`, `OfferScorer`, `ProfileSummarizer` |
| Dominio | `src/job_helper/domain/**` | `JobOffer`, `Criteria`, exclusiones, deduplicación, `VolumeBudget`, `human_pacer`, `session_policy`, `risk_signal` |
| Infraestructura | `src/job_helper/infrastructure/**` | `browser/`: `ChromeSession`, `port_lease`, `sleep`. `storage/`: `criteria`, `run_block`, `run_log`. `ai/`: previsto |
| Shared | `src/job_helper/shared/**` | Catálogo de errores transversal |
| Platform | — | Playwright como dependencia; no es código fuente |
| Raíz de composición | `src/job_helper/composition.py` | Conecta adaptadores con casos de uso |
| Pruebas | `tests/**` | `tests/domain/`, `tests/application/`, `tests/infrastructure/`; dobles sin red |
| Plantillas locales | `profile.example.md`, `criteria.example.yaml` | Raíz, fuera de capas. `profile.md` y `criteria.yaml` no se versionan. |

## Módulos

- Un módulo lógico: `job_helper`.
- API pública: `import job_helper` y `job_helper.composition`.

## Recorte v1 (producto)

- Lista diaria de 0–5 ofertas; límites y exclusiones en `criteria.yaml` local.
- LangChain y LangGraph solo en `infrastructure/ai/` cuando se añadan.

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

## Framework

| Ruta impuesta | Rol | Restricción |
| --- | --- | --- |
| `pyproject.toml` | Build | uv, Python 3.13 |
| `playwright` (dependencia) | Platform | Solo `infrastructure/browser/` |
| `jupyter` (dependencia) | Presentación | Solo notebooks |

## Errores de dominio y técnicos

- Entrega de dominio: excepciones Python (`DomainError` en `job_helper.shared.errors`; reexportadas en `job_helper.domain`).
- Modelos de valor: Pydantic con `DomainModel` (`frozen=True`, `extra="forbid"`) en `domain/model.py`; `VolumeBudget` es inmutable y devuelve copias al consumir cupo.
- Carga de criterios: `load_criteria` en `infrastructure/storage/criteria.py`; fallos con `CriteriaLoadError`. `ExecutionLimits` exige valores no negativos y rechaza `max_searches`, `max_offers_opened` y `max_profiles_visited` por encima de los topes duros 3/30/3 (no recorta en silencio). Cada búsqueda admite varias `modalities`; `primary_modality` en preferencias orienta la puntuación y no filtra ofertas en `find_exclusion`.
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
4. **Sin Playwright** fuera de `infrastructure/browser`.
5. **Sin `composition`**: dominio, aplicación e infraestructura no importan la raíz de composición.

## Excepciones y decisiones

| Fecha | Regla | Decisión | Motivo |
| --- | --- | --- | --- |
| 2026-12-01 | LangGraph | Solo `infrastructure/ai/` | Dominio y aplicación sin frameworks LLM |
| 2026-12-01 | Fronteras | `lint-imports` en local | Sin CI todavía |
| 2026-12-03 | Ollama | Instalación nativa en Windows, sin Docker | Herramienta local personal; menos sobrecarga que un contenedor |
| 2026-12-03 | `criteria.yaml` | `company_trust_signals` solo en la raíz del fichero | Una sola lista para preferencias y reglas |