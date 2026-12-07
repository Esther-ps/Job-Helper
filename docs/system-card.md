<!-- setup-compliance sha256=492b3a8693ff00ccfd4be8962fa032cccf19db6feb985f33a3dd49bc9cebe3e9 -->
# System card

Fecha: 2026-12-05.

## Descripción del sistema

job-helper corre en Windows local. Python 3.13 gestionado con uv; paquete `job_helper` en capas (`domain`, `application`, `infrastructure`, notebooks). No hay entrada CLI en `pyproject.toml`: la interfaz principal es `notebooks/daily_shortlist.ipynb` (`uv run jupyter notebook`), que delega en `composition.py`; la terminal usa `build_app().run_daily_selection()`. El flujo carga perfil y criterios, recoge ofertas (`OfferSource`), puntúa con `score_offer` / `score_offers` y devuelve 0–5 ofertas por encima de `fit_threshold`. Groq (`GroqFitExplainer`) es opcional y solo explica; `GroqCoverLetterGenerator` genera cartas bajo demanda en el notebook sin tocar SQLite; Mem0 es auxiliar y no sustituye a SQLite para ids procesados.

Persistencia: `data/offer-scores.sqlite` (estado operativo); Mem0 con FastEmbed local, Qdrant en Docker (`data/qdrant-storage`), historial `data/mem0-history.db`; telemetría Mem0 desactivada antes del import. Registro de ejecuciones: `data/runs.jsonl` con `completed`, `completed_empty`, `completed_partial` o `failed`.

Del PC hacia Groq (explicación o carta bajo demanda): perfil, criterios y campos de `JobOffer` (y puntuación en explicación). No salen el almacén SQLite ni datos de contacto. El producto no usa LangChain ni LangGraph; Qdrant solo como almacén de Mem0, no como buscador de ofertas.

Fuente: README.md; pyproject.toml; docs/ARCHITECTURE.md

## Uso previsto y fuera de uso

- **Uso previsto:** Una persona filtra y prioriza ofertas de empleo en su propio PC.
- **Usuarios:** Titular del repositorio (uso personal).
- **Fuera de uso:** SaaS multiusuario, decisiones automatizadas sobre candidatos ajenos, almacenamiento centralizado de CVs.

Fuente: docs/CONSTITUTION.md; README.md

## Modelos y datos

Dependencias actuales: Playwright, Jupyter Notebook (sin JupyterLab), Pydantic, groq, mem0ai, fastembed. El modelo de Groq lo fija la titular en `GROQ_MODEL` (explicación y cartas). Embeddings Mem0: FastEmbed `BAAI/bge-small-en-v1.5` en local. Sin dataset propio versionado.

Fuente: pyproject.toml; `.env.example`; `src/job_helper/infrastructure/ai/groq_fit_model.py`; `src/job_helper/infrastructure/ai/groq_cover_letter.py`

## Evaluación

Pruebas: `uv run pytest`. Fronteras: `uv run lint-imports`. La titular valida manualmente la lista diaria. Sin registro Langfuse activo.

Fuente: README.md; tests/test_import.py

## Limitaciones y riesgos

- Lista 0–5 ofertas orquestada por código; la titular decide candidaturas y envío de cartas.
- Cartas solo bajo demanda en notebook; portapapeles nativo en Windows (manual en Jupyter en Docker).
- `fit_threshold` 0–100; cupos comprobados antes de navegar.
- Cupo agotado: `completed_partial` y ofertas parciales puntúadas.
- Parser HTML de LinkedIn no validado contra producción (solo fixtures ficticios).
- Clasificación AI Act: `docs/ai-act.md`; privacidad: `docs/dpia.md`; amenazas: `docs/security.md`.

Fuente: docs/CONSTITUTION.md; docs/ai-act.md; docs/dpia.md; docs/security.md

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.