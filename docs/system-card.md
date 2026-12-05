<!-- setup-compliance sha256=492b3a8693ff00ccfd4be8962fa032cccf19db6feb985f33a3dd49bc9cebe3e9 -->
# System card

Fecha: 2026-12-04.

## Descripción del sistema

job-helper corre en Windows local. Python 3.13 gestionado con uv; paquete `job_helper` en capas (`domain`, `application`, `infrastructure`, notebooks). v1 ofrece plantillas de perfil/criterios, sesión de Chrome con Playwright, pausas humanas, freno de ejecución, recogida de ofertas (`OfferSource`) y puntuación determinista (`score_offer` / `score_offers`). El llamador pasa `seen_ids=score_store.seen_ids()` a `collect_offers`; `score_offers` omite solo esos ids (Mem0 no sustituye a SQLite). Groq (`GroqFitExplainer`) es opcional, solo explica y las respuestas se validan antes de persistir. SQLite guarda el estado operativo (ids, puntuación total, puntuación por dimensión y motivos) en `data/offer-scores.sqlite`; Mem0 local guarda hechos auxiliares con FastEmbed (Qdrant en Docker y `data/qdrant-storage`, historial `data/mem0-history.db`, caché en `data/huggingface`, telemetría desactivada antes del import). Del PC salen hacia Groq, si hay explicación, el perfil, los criterios, el texto de oferta y la puntuación ya calculada. No salen el almacén local ni datos de contacto. FastEmbed corre en el PC. LangChain y LangGraph siguen previstos en `infrastructure/ai/`. Qdrant como buscador del producto no está implementado.

Fuente: README.md; pyproject.toml; docs/ARCHITECTURE.md

## Uso previsto y fuera de uso

- **Uso previsto:** Una persona filtra y prioriza ofertas de empleo en su propio PC.
- **Usuarios:** Titular del repositorio (uso personal).
- **Fuera de uso:** SaaS multiusuario, decisiones automatizadas sobre candidatos ajenos, almacenamiento centralizado de CVs.

Fuente: docs/CONSTITUTION.md; README.md

## Modelos y datos

Dependencias actuales: Playwright, Jupyter, Pydantic, groq, mem0ai, fastembed. Sin pesos propios en el repo. El modelo de Groq lo fija la titular en `GROQ_MODEL` (solo explicación). Embeddings Mem0: FastEmbed `BAAI/bge-small-en-v1.5` en local. Datos de entrenamiento: no hay dataset propio versionado.

Fuente: pyproject.toml; `.env.example`; `src/job_helper/infrastructure/ai/groq_fit_model.py`

## Evaluación

Pruebas: `uv run pytest`. Fronteras: `uv run lint-imports`. La titular valida manualmente la lista diaria de ofertas. Sin registro local de trazas (Langfuse) activo.

Fuente: README.md; tests/test_import.py

## Limitaciones y riesgos

Listado limitado a 0–5 ofertas: `build_app().run_daily_selection()` orquesta recogida, puntuación y presentación; Groq explica si hay clave. Groq explica si hay clave. `fit_threshold` va de 0 a 100 y el cupo se comprueba antes de navegar y se consume solo tras el éxito; si el cupo se agota después de haber procesado ofertas, `collect_offers` lanza `OfferCollectionQuotaExceeded` con el progreso parcial. El adaptador de LinkedIn valida URLs de ficha (HTTPS, host y ruta `/jobs/view/{id}`) antes y después de navegar; el parser HTML (`offer_page_parse.py`) espera atributos `data-*` documentados en su cabecera y **no** está validado contra el DOM real de LinkedIn (solo fixtures ficticios). Clasificación AI Act en `docs/ai-act.md`; privacidad en `docs/dpia.md`; amenazas en `docs/security.md`.

Fuente: docs/CONSTITUTION.md; docs/ai-act.md; docs/dpia.md; docs/security.md

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
