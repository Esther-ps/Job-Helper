# Mapa de capas

job-helper se ejecuta en el Windows local. El código Python vive bajo `src/job_helper/`. Este documento es la referencia única de dónde va cada fichero.

## Mapa de capas

| Rol | Ruta o glob | Notas |
| --- | --- | --- |
| Presentación | `notebooks/*.ipynb` | Interfaz Jupyter prevista; solo llama a `composition.py` |
| Aplicación | `src/job_helper/application/**` | Casos de uso; puertos `OfferSource`, `OfferScorer`, `ProfileSummarizer` |
| Dominio | `src/job_helper/domain/**` | `JobOffer`, filtros, deduplicación, `VolumeBudget`, `HumanPacer` |
| Infraestructura | `src/job_helper/infrastructure/**` | `browser/`, `ai/`, `storage/` |
| Shared | — | Sin carpeta hasta que haga falta |
| Platform | — | Playwright como dependencia; no es código fuente |
| Raíz de composición | `src/job_helper/composition.py` | Conecta adaptadores con casos de uso |
| Pruebas | `tests/**` | Suite actual: `tests/test_import.py` y `tests/test_local_templates.py` |
| Plantillas locales | `profile.example.md`, `criteria.example.yaml` | Raíz, fuera de capas. `profile.md` y `criteria.yaml` no se versionan. |

## Módulos

- Un módulo lógico: `job_helper`.
- API pública: `import job_helper` y `job_helper.composition`.

## Recorte v1 (producto)

- Lista diaria de 0–5 ofertas; límites y exclusiones en `criteria.yaml` local.
- LangChain y LangGraph solo en `infrastructure/ai/` cuando se añadan.

## Framework

| Ruta impuesta | Rol | Restricción |
| --- | --- | --- |
| `pyproject.toml` | Build | uv, Python 3.13 |
| `playwright` (dependencia) | Platform | Solo `infrastructure/browser/` cuando haya código |
| `jupyter` (dependencia) | Presentación | Solo notebooks |

## Intensidad y organización

- Intensidad: `job_helper`: completa.
- Organización: por capa bajo `src/job_helper/`.
- Nombres: `snake_case` en módulos; PascalCase en tipos.

## Estilo de los casos de uso

Funciones fábrica en `application/` cuando existan casos de uso.

## Errores de dominio

- Entrega: excepciones de Python.
- Catálogo: previsto en `domain/` cuando haya reglas.

## Verificación de fronteras

- Herramienta: **import-linter** (`[tool.importlinter]` en `pyproject.toml`).
- Comando: `uv run lint-imports`
- Linter y formato: `uv run ruff check`, `uv run ruff format --check`

Contratos:

1. **Capas**: `composition` → `infrastructure` → `application` → `domain` (layers).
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