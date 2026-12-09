<!-- setup-compliance sha256=492b3a8693ff00ccfd4be8962fa032cccf19db6feb985f33a3dd49bc9cebe3e9 -->
# System card

Fecha: 2026-12-09.

## Descripción del sistema

job-helper corre en Windows local. Python 3.13 gestionado con uv; paquete `job_helper` en capas (`domain`, `application`, `infrastructure`, notebooks). No hay entrada CLI en `pyproject.toml`: la interfaz principal es `notebooks/daily_shortlist.ipynb` (`uv run jupyter notebook`), que delega en `composition.py`; la terminal usa `build_app().run_daily_selection()`. El flujo carga perfil y criterios, recoge ofertas (`OfferSource`), puntúa con `score_offer` / `score_offers` y devuelve 0–5 ofertas por encima de `fit_threshold`. Groq (`GroqFitExplainer`) es opcional y solo explica; `GroqCoverLetterGenerator` y `GroqAdaptedCvGenerator` generan cartas y currículums adaptados bajo demanda en el notebook (`generate_offer_documents`) sin tocar SQLite; Mem0 es auxiliar y no sustituye a SQLite para ids procesados.

Persistencia: `data/offer-scores.sqlite` (puntuaciones, explicaciones y `offer_snapshot` con descripción de oferta para recuperación); Mem0 con FastEmbed local, Qdrant en Docker (`data/qdrant-storage`), historial `data/mem0-history.db`; telemetría Mem0 desactivada antes del import. Registro de ejecuciones: `data/runs.jsonl` con `completed`, `completed_empty`, `completed_partial` o `failed`.

Del PC hacia Groq (solo si la titular lo activa): **explicación** — perfil redactado, rúbrica, puntuación local y campos de oferta; **carta** — perfil y preferencias con saneamiento reforzado, oferta, plantilla, cuerpo del CV modelo sin contacto y `fit_hints` opcionales; **CV adaptado** — cuerpo del modelo saneado sin contacto ni foto; identidad y foto se fusionan en local. Los filtros son heurísticos; Groq procesa en su nube. No se envía el fichero SQLite ni contacto de ficha. Documentos en `data/offers/{id}/` (Markdown y PDF ReportLab). LinkedIn: sesión personal sin aval del portal. El producto no usa LangChain ni LangGraph; Qdrant solo como almacén de Mem0.

Fuente: README.md; pyproject.toml; docs/ARCHITECTURE.md

## Uso previsto y fuera de uso

- Uso previsto: recoger, filtrar y puntuar ofertas de LinkedIn para una persona, con una lista diaria de hasta cinco. La recolección escribe la consulta en la caja de búsqueda y la ubicación en la caja del filtro de ubicación, y hace clic en los filtros de ubicación y fecha.
- Usuarios: una sola persona, la que configura el proyecto. No hay política de uso compartido: compartir la herramienta o sus datos locales queda fuera del alcance declarado.
- Fuera de uso: automatizar el login, hacer clic en resultados de LinkedIn o escribir en cualquier campo distinto de la caja de búsqueda y la caja de ubicación del filtro, tomar decisiones sobre personas, usar el perfil real de Chrome, usar datos reales con la API de OpenCode antes de verificar el contrato de encargo.

Fuente: docs/CONSTITUTION.md; README.md

## Modelos y datos

Dependencias actuales: Playwright, Jupyter Notebook (sin JupyterLab), Pydantic, groq, mem0ai, fastembed, reportlab. El modelo de Groq lo fija la titular en `GROQ_MODEL` (explicación, cartas y CV). Embeddings Mem0: FastEmbed `BAAI/bge-small-en-v1.5` en local. Sin dataset propio versionado.

Fuente: pyproject.toml; `.env.example`; `src/job_helper/infrastructure/ai/groq_fit_model.py`; `src/job_helper/infrastructure/ai/groq_cover_letter.py`; `src/job_helper/infrastructure/ai/groq_adapted_cv.py`

## Evaluación

Pruebas: `uv run pytest`. Fronteras: `uv run lint-imports`. La titular valida manualmente la lista diaria. Sin registro Langfuse activo.

Fuente: README.md; tests/test_import.py

## Limitaciones y riesgos

- Lista 0–5 ofertas orquestada por código; la titular decide candidaturas y el envío de carta y CV.
- Documentos bajo demanda en notebook: lote carta + CV para ofertas ≥ umbral (`data/offers/{id}/`); workspace de carta con borrador en sesión y exportación a `cover-letter.md`; portapapeles nativo en Windows (manual en Jupyter en Docker).
- Modo prueba sin Groq: ofertas desde JSON locales, sin red ni APIs externas.
- `fit_threshold` 0–100; cupos comprobados antes de navegar.
- Cupo agotado: `completed_partial` y ofertas parciales puntúadas.
- Parser HTML de LinkedIn no validado contra producción (solo fixtures ficticios).
- Clasificación AI Act: `docs/ai-act.md`; privacidad: `docs/dpia.md`; amenazas: `docs/security.md`.

Fuente: docs/CONSTITUTION.md; docs/ai-act.md; docs/dpia.md; docs/security.md

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.