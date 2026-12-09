# Mapa de capas

job-helper se ejecuta en el Windows local. El código Python vive bajo `src/job_helper/`. Este documento es la referencia única de dónde va cada fichero.

## Mapa de capas

| Rol | Ruta o glob | Notas |
| --- | --- | --- |
| Presentación | `notebooks/*.ipynb` | Interfaz Jupyter Notebook (`daily_shortlist.ipynb`); solo llama a `composition.py` (HTML en `application/notebook_*.py`, documentos de candidatura en `application/notebook_offer_documents.py`, cartas por oferta en `application/notebook_cover_letter.py`). Modo prueba usa `data/notebook-prueba` aislado; Groq opcional (`prueba_groq_enabled`, desactivado por defecto); recupera shortlist guardada si la pasada no puntuó ofertas nuevas. Rutas vía `application/project_root.py` |
| Aplicación | `src/job_helper/application/**` | Puertos `BrowserSession`, `RunBlocker`, `RunLogWriter`, `RunLock`, `OfferSource`, `FitExplainer`, `CoverLetterGenerator`, `AdaptedCvGenerator`, `CvPdfRenderer`, `OfferScoreStore`, `OfferMemory`; `RunBrake`, `build_run_brake`, `collect_offers`, `score_offers`, `run_daily_offer_selection`, `generate_cover_letter`, `generate_adapted_cv`, `generate_offer_documents` (bajo demanda, sin tocar SQLite). Comprobaciones Groq compartidas en `generated_document_checks`. El flujo diario pasa `collection_skip_plan` (puntuadas + exclusiones por criterios; no `detail_unreadable`) a `collect_offers` y luego `score_offers` |
| Dominio | `src/job_helper/domain/**` | `JobOffer`, `OfferFit`, `score_offer`, `Criteria`, exclusiones, deduplicación, `VolumeBudget`, `build_linkedin_search_url`, `human_pacer`, `session_policy`, `risk_signal` |
| Infraestructura | `src/job_helper/infrastructure/**` | `browser/`: `ChromeSession`, `port_lease`, `sleep`, `page_driver`, `offer_page_parse`, `linkedin_offer_source`. `storage/`: `criteria`, `profile`, `cv_model`, `run_block`, `run_log`, `file_offer_source`, `offer_score_sqlite`, `reportlab_cv_pdf` (`ReportLabCvPdfRenderer`). `ai/`: `GroqFitExplainer`, `GroqCoverLetterGenerator`, `GroqAdaptedCvGenerator`, `Mem0OfferMemory` (FastEmbed). No hay dependencias LangChain/LangGraph en el producto; import-linter reserva Groq/Mem0/FastEmbed en `infrastructure/ai/`, Playwright en `browser/` y ReportLab en `storage/` |
| Shared | `src/job_helper/shared/**` | Catálogo de errores transversal |
| Platform | — | Playwright como dependencia; no es código fuente |
| Raíz de composición | `src/job_helper/composition.py` | `build_app`, `JobHelperApp.run_daily_selection`, `load_recovered_selection`; `FileRunLock` en `data/run.lock`; LinkedIn (`ChromeSession` + `linkedin_offer_source`) o ficheros (`file_offer_source`). En modo FILE de terminal: Mem0 nulo y sin Groq salvo notebook en prueba con `prueba_groq_enabled`. Cierre Chrome y registro tras el caso de uso; `DailySelectionIncompleteError` si la selección existe pero falla cierre o log. Fallos de preparación: `record_preparation_failure` → `failed` |
| Pruebas | `tests/**` | `tests/domain/`, `tests/application/`, `tests/infrastructure/`; dobles de `FitExplainer` y `OfferMemory` sin red |
| Plantillas locales | `profile.example.md`, `criteria.example.yaml`, `cv.example.md`, `templates/cover_letter.md` | Raíz o `templates/`, fuera de capas. `profile.md`, `criteria.yaml` y `cv.md` no se versionan. |

## Módulos

- Un módulo lógico: `job_helper`.
- API pública: `import job_helper` y `job_helper.composition`.

## Flujo de selección diaria

Punto de entrada: `job_helper.composition.build_app()` → `JobHelperApp.run_daily_selection()` → `run_daily_offer_selection` en aplicación.

```mermaid
sequenceDiagram
  participant U as Titular
  participant C as composition
  participant D as daily_offer_selection
  participant B as RunBrake
  participant S as OfferSource
  participant P as score_offers
  participant Q as SQLite

  U->>C: run_daily_selection()
  C->>C: load_profile, load_criteria
  alt modo LinkedIn
    C->>C: ensure_run_not_blocked
    C->>C: ChromeSession start/connect
  end
  C->>D: run_daily_offer_selection
  D->>B: start(limits)
  D->>Q: seen_ids()
  D->>S: collect_offers (visto + exclusiones + cupo)
  D->>P: score_offers (reglas + Groq opcional)
  D->>D: limit_daily_selection (máx. 5)
  D->>B: finish(result)
  D-->>U: DailySelectionResult + informe
```

Valores de `result` en `data/runs.jsonl`:

| Valor | Significado |
| --- | --- |
| `completed` | Selección con al menos una oferta por encima del umbral. |
| `completed_empty` | Ejecución correcta; ninguna oferta supera `fit_threshold`. |
| `completed_partial` | Cupo de volumen agotado tras recoger progreso; se puntúa lo acumulado. |
| `failed` | Error (p. ej. SQLite o lectura del estado); no se considera éxito. |
| `stopped_by_risk` | Freno por señal de riesgo en navegación (registro vía `observe`). |

Errores de escritura del registro (`RunPersistenceError`) no se ocultan. Fallo al persistir en SQLite durante `score_offers` lanza `OfferScoreStoreError` y la ejecución queda como `failed` (persistencia atómica por lote con `put_all`). En modo LinkedIn, `composition` cierra Chrome antes de escribir el `result` final en `runs.jsonl`; si el cierre falla tras un caso de uso correcto, el registro es `failed`. Si falla la carga de perfil/criterios, Chrome o el bloqueo previo a `start`, `composition` registra `failed` con `record_preparation_failure`.

## Sesión de Chrome y LinkedIn

LinkedIn no avala ni certifica esta herramienta. El adaptador automatiza la interfaz web con la sesión personal de la titular; el cumplimiento de los términos del portal es responsabilidad de quien la usa.

`ChromeSession` (`infrastructure/browser/chrome_session.py`) usa un perfil dedicado en `.job-helper/chrome-profile` (gitignore), no el perfil personal de Chrome.

1. **Primer acceso:** `first_login()` abre Chrome visible; la titular inicia sesión en LinkedIn y cierra el navegador. Desde Jupyter, `JobHelperApp.notebook_linkedin_manual_login()` delega en `first_login()` sin quitar `run-block`; la selección con Playwright/CDP se lanza en un hilo dedicado (`application/notebook_execution.py`) para no interferir con el kernel.
2. **Automatización:** `start()` arranca Chrome con depuración en `127.0.0.1`, guarda el puerto en `data/chrome-port`; `connect()` enlaza por CDP con Playwright. `decide_session` exige cookie `li_at` válida y rechaza `navigator.webdriver`.
3. **Cierre:** `close()` termina Chrome y libera el puerto.

En modo LinkedIn, `composition` llama a `ensure_run_not_blocked` **antes** de `ChromeSession.start()`. No hay headless ni flags de evasión. Las pausas las calcula `domain/human_pacer.py`; el `sleep` real está en `infrastructure/browser/sleep.py`.

El adaptador `linkedin_offer_source` valida URLs de ficha. En modo **interactivo** (por defecto) abre Jobs, escribe palabras clave y ubicación en el buscador, aplica filtros vía URL y explora el listado con scroll y pausas de ~30 s (`search_browse_step_delay`, mínimo dos pasos por búsqueda). Al abrir una ficha, `linkedin_job_detail_interaction.py` espera la descripción, pulsa «Ver más» / «Show more» si hace falta y lee el texto del DOM; `linkedin_live_parse.py` y `offer_page_parse.py` actúan como respaldo. Si una ficha sigue sin descripción legible, `collect_offers` la omite y continúa con las siguientes. La compatibilidad con el DOM real puede variar cuando LinkedIn cambie el HTML.

## Puntuación y explicación

- **Dominio:** `score_offer` devuelve total 0–100 y `OfferDimensionScores` (rúbrica en `Criteria.rubric`). `stack_fit` usa `parse_stack_domains_for_scoring` sobre `## Stack` (peso 100 dominado, 50 en aprendizaje) y promedia solo los ámbitos que la oferta activa. `seniority` compara el nivel de la oferta con los declarados en `## Experiencia` (`**Ámbito (nivel):**`) y, en su defecto, con la línea introductoria del Stack; no escanea el resto del perfil.
- **Aplicación:** `score_offers` calcula el lote y filtra por `fit_threshold`; `run_daily_offer_selection` rellena snapshots vacíos (`offer_snapshot_backfill`), re-puntúa ofertas SQLite con huella obsoleta (`stale_offer_rescore`), recoge en LinkedIn y persiste. Tras guardar, `explanation_backfill` solicita Groq solo para filas con huella actual y explicación pendiente o fallida, sin recalcular la puntuación. La shortlist de recuperación se sincroniza con el almacén (`recovery_sync`). El notebook muestra shortlist actual e historial del snapshot (`historical_offers_for_display`) sin mezclar métricas. Explicaciones Groq: `ExplanationStatus` (`not_evaluated`, `generation_failed`, `rejected`, …) y etiquetas en UI según configuración del kernel.
- **Mem0:** `open_offer_memory` devuelve memoria nula si el SDK no arranca; `remember` fallido no aborta la valoración. SQLite es la única fuente de ids ya procesados para omitir ofertas.
- **SQLite (`offer_snapshot`):** al puntuar, `snapshot_job_offer` serializa el `JobOffer` completo (incluye `description`) en la columna `offer_snapshot` para `stale_offer_rescore` y recuperación sin reabrir LinkedIn. La tabla `daily_selection_recovery` guarda la shortlist serializada. El contacto visible en ficha no se persiste.
- **Groq:** `GroqFitExplainer` envía puntuación, rúbrica y oferta parcial con `redact_contact_text`. `GroqCoverLetterGenerator` y `GroqAdaptedCvGenerator` usan `sanitize_text_for_cover_letter_prompt`, `redact_offer_mapping` y comprobaciones de PII en `generated_document_checks`; el CV envía el cuerpo del modelo sin bloque de contacto y fusiona identidad en local. No sustituye una anonimización garantizada.

## Recorte v1 (producto)

- Lista diaria de 0–5 ofertas; límites y exclusiones en `criteria.yaml` local.
- La puntuación 0–100 la calcula `score_offer` en dominio, con puntuación por dimensión. `stack_fit` agrupa competencias por ámbito y pondera dominado y en aprendizaje sin mezclar sectores irrelevantes. Groq (`GroqFitExplainer` en `infrastructure/ai/`) solo explica, y es opcional; las respuestas se validan de forma estricta y se sanitizan antes de persistir. Cartas y CV adaptado (`GroqCoverLetterGenerator`, `GroqAdaptedCvGenerator`, `generate_cover_letter`, `generate_adapted_cv`, `generate_offer_documents`) son bajo demanda en el notebook, para ofertas ya en la selección con puntuación ≥ `fit_threshold` en el lote, sin escribir en SQLite ni alterar puntuaciones. Destino: `{data_dir}/offers/{id_seguro}/`. El PDF del CV lo genera `ReportLabCvPdfRenderer` en `infrastructure/storage/`. Mem0 (`Mem0OfferMemory`) en `infrastructure/ai/`: FastEmbed, Qdrant vía `QDRANT_URL` (servidor `docker compose`, almacenamiento `data/qdrant-storage`), historial `data/mem0-history.db`, caché `data/fastembed-cache` y `data/huggingface`; telemetría y rutas locales se fijan antes de importar `mem0`. SQLite es la única fuente de ids ya procesados; `score_offers` no repite ids en la misma ejecución. El ecosistema LangChain no forma parte del producto; el contrato import-linter que nombra librerías LangChain es una valla de frontera. Qdrant como buscador del producto no está implementado.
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
| Diagnóstico de recogida/puntuación (notebook) | `application/selection_diagnostics.py`, `application/notebook_presenter.py` (motivo por id al descartar ficha) |
| Motivos de ficha no puntuable | `domain/job_detail_discard.py`, `infrastructure/browser/linkedin_job_detail_page.py` |
| Pausas al abrir ficha (≤~20 s) | `domain/human_pacer.py` (`offer_step_delay`, `offer_reading_delay`, `offer_detail_wait_budget_ms`) |
| Recoger ofertas (`collect_offers`) | `application/offer_collection.py`. `collection_skip_plan` + `record_exclusion` solo para exclusiones de criterios (`excluded` en SQLite). Las fichas ilegibles no se persisten; registros antiguos `excluded` vacíos migran a `detail_unreadable`. Cupo de apertura 0 tras búsqueda OK → `OfferCollectionQuotaExceeded`, no `failed` técnico. |
| Selección diaria (`run_daily_offer_selection`) | `application/daily_offer_selection.py`. Orquesta bloqueo, recogida, puntuación, tope de cinco ofertas (`limit_daily_selection`) y texto de presentación. Con `finalize_run=False` (LinkedIn), deja el registro al caller tras cerrar Chrome. Registra `completed`, `completed_empty`, `completed_partial` o `failed` en `runs.jsonl`; no oculta `RunPersistenceError`. `composition` llama a `ensure_run_not_blocked` antes de Chrome. |
| Construir URL de búsqueda | `domain/search_url.py` |
| Adaptador de LinkedIn | `infrastructure/browser/linkedin_offer_source.py`, `page_driver.py`, `offer_page_parse.py` |
| Importación desde fichero | `infrastructure/storage/file_offer_source.py` |
| Cargar perfil (`load_profile`) | `infrastructure/storage/profile.py` |
| Puntuar una oferta (`score_offer`) | `domain/offer_scoring.py` |
| Puntuar ofertas (`score_offers`) | `application/offer_scoring.py`. Calcula con `score_offer`; `fit_explainer` opcional (`explain` + `sanitize_fit_explanation`). Omite ids solo de `score_store.seen_ids()`. Lo invoca `run_daily_offer_selection`. |
| Stack del perfil (`parse_stack_domains_for_scoring`, `parse_domain_seniority_levels`) | `domain/profile_stack.py`, `domain/profile_seniority.py` |
| Encaje de oferta (`OfferFit`) | `domain/offer_fit.py` (incluye `OfferDimensionScores`) |
| Puerto `FitExplainer` (`explain`) | `application/fit_explainer.py` |
| Puerto `OfferScoreStore` | `application/offer_score_store.py` |
| Puerto `OfferMemory` | `application/offer_memory.py` |
| Adaptador Groq (`GroqFitExplainer`) | `infrastructure/ai/groq_fit_model.py`. `open_fit_explainer` devuelve `None` si falta configuración o falla la inicialización del cliente SDK. |
| Carta de presentación (`generate_cover_letter`) | `application/cover_letter_service.py`; validación sintáctica en `application/cover_letter_validator.py` (solo es/en); contrastación en `application/cover_letter_grounding.py` y `application/cover_letter_profile_evidence.py` (hechos también del CV modelo); PII y grounding de salida vía `application/generated_document_checks.py`; saneamiento de prompt en `domain/cover_letter_prompt_sanitizer.py`; UI por oferta en `application/notebook_cover_letter.py` y `application/notebook_cover_letter_session.py` (borradores en memoria de sesión); portapapeles Windows nativo en `application/notebook_clipboard.py` (manual en Docker); `export_cover_letter_markdown` escribe `offers/{id}/cover-letter.md` cuando la titular exporta. Puerto `CoverLetterGenerator`; adaptador `GroqCoverLetterGenerator`. No escribe en SQLite ni en `runs.jsonl`. |
| Currículum adaptado (`generate_adapted_cv`) | `application/adapted_cv_service.py`; modelo `AdaptedCv` en `domain/adapted_cv.py`; parseo `domain/cv_model.py`; carga `infrastructure/storage/cv_model.py` (`load_cv_model`). Puerto `AdaptedCvGenerator`; adaptador `GroqAdaptedCvGenerator`. Contacto y foto se fusionan en local tras validar el cuerpo. |
| Paquete por oferta (`generate_offer_documents`) | `application/offer_documents.py`: carta y CV independientes por `OfferFit` con `score >= fit_threshold`; un fallo no aborta el lote. Rutas `application/offer_document_export.py` (`default_offer_dir` → `{data_dir}/offers/{id_seguro}/`). UI del lote en `application/notebook_offer_documents.py`. |
| PDF del CV (`CvPdfRenderer`) | Puerto `application/cv_pdf_renderer.py`; adaptador `infrastructure/storage/reportlab_cv_pdf.py` (`ReportLabCvPdfRenderer`). |
| Mem0 local (FastEmbed) | `infrastructure/ai/mem0_offer_memory.py` |
| SQLite de puntuaciones (estado operativo) | `infrastructure/storage/offer_score_sqlite.py` |

## Framework

| Ruta impuesta | Rol | Restricción |
| --- | --- | --- |
| `pyproject.toml` | Build | uv, Python 3.13 |
| `playwright` (dependencia) | Platform | Solo `infrastructure/browser/` |
| `jupyter` (dependencia) | Presentación | `uv run jupyter notebook`; sin JupyterLab |
| `groq`, `mem0ai`, `fastembed` (dependencias) | Infraestructura | Solo `infrastructure/ai/` |
| `reportlab` (dependencia) | Infraestructura | Solo `infrastructure/storage/` |

## Errores de dominio y técnicos

- Entrega de dominio: excepciones Python (`DomainError` en `job_helper.shared.errors`; reexportadas en `job_helper.domain`).
- Modelos de valor: Pydantic con `DomainModel` (`frozen=True`, `extra="forbid"`) en `domain/model.py`; `VolumeBudget` es inmutable y devuelve copias al consumir cupo. `ensure_search_available` y `ensure_offer_available` comprueban el cupo antes de navegar; `consume_search` y `consume_offer_opened` lo consumen solo tras el éxito. `ExecutionLimits.fit_threshold` va de 0 a 100.
- Carga de criterios: `load_criteria` en `infrastructure/storage/criteria.py`; fallos con `CriteriaLoadError`. Carga de perfil: `load_profile` en `infrastructure/storage/profile.py`; fallos con `ProfileLoadError` (`profile.load`). `ExecutionLimits` exige valores no negativos y rechaza `max_searches`, `max_offers_opened` y `max_profiles_visited` por encima de los topes duros 3/30/3 (no recorta en silencio). Cada búsqueda admite varias `modalities`; `primary_modality` en preferencias orienta la puntuación y no filtra ofertas en `find_exclusion`.
- Puntuación: cada dimensión guarda valor y estado (`evaluated` / `unknown` / `legacy` en SQLite y `OfferFit`). Las reglas `unknown_dimension_score` en `criteria.rules` fijan el valor cuando falta dato (salvo salario: `missing_salary_does_not_penalize`). El encaje técnico y la seniority leen `## Stack` y `## Experiencia` ignorando ejemplos entre backticks; la seniority prioriza `**Ámbito (nivel):**` en Experiencia. La huella `scoring_criteria_fingerprint` resume rúbrica, preferencias de puntuación, versión del motor y el perfil canónico (ámbitos y niveles parseados); la recogida y `score_offers` omiten ids solo si la huella coincide, de modo que un cambio de perfil o de reglas fuerza reevaluación y nuevas explicaciones Groq. Confianza y tamaño usan señales extraídas del HTML parseado de la ficha (`company_trust_signals`, `company_employee_range` en `JobOffer`). `OfferScoreStatus` incluye `seen`, `discarded`, `excluded` (huella `exclusion_criteria_fingerprint`) y `detail_unreadable`. `put_all` es atómico; espejo JSON desde SQLite. Mem0 solo tras SQLite. `run.lock` independiente de `run-block`.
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
4. **Sin Groq, Mem0 ni FastEmbed** fuera de `infrastructure/ai`.
5. **Sin Playwright** fuera de `infrastructure/browser`.
6. **Sin ReportLab** fuera de `infrastructure/storage`.
7. **Sin `composition`**: dominio, aplicación e infraestructura no importan la raíz de composición.
