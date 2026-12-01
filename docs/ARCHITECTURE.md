# Mapa de capas

job-helper se ejecuta en el Windows local. El código Python vive bajo `src/job_helper/`. Docker queda reservado para Ollama en una issue posterior. Este documento es la referencia única de dónde va cada fichero.

## Mapa de capas

| Rol | Ruta o glob | Notas |
| --- | --- | --- |
| Presentación | `notebooks/*.ipynb` | Interfaz Jupyter; solo llama a `composition.py` |
| Aplicación | `src/job_helper/application/**` | Casos de uso; puertos `OfferSource`, `OfferScorer`, `ProfileSummarizer` |
| Dominio | `src/job_helper/domain/**` | `JobOffer`, filtros, deduplicación, `VolumeBudget`, `HumanPacer` |
| Infraestructura | `src/job_helper/infrastructure/**` | Subpaquetes `browser/`, `ai/`, `storage/` |
| Shared | — | No se usa en v1 |
| Platform | — | Runtime de Playwright (dependencia), no código fuente |
| Raíz de composición | `src/job_helper/composition.py` | Conecta adaptadores con casos de uso |
| Pruebas | `tests/**` | pytest |

## Módulos

- Un módulo lógico: `job_helper` (ranking diario y, más adelante, más ayudas de búsqueda).
- API pública: `import job_helper` y entrada `job_helper.composition`.

## Recorte v1 (producto)

- Lista diaria de 0–5 ofertas de LinkedIn que encajan; máximo 20 candidatas leídas por ejecución.
- Entrada al principio: ficheros en `data/` (sin commitear).
- LangChain y LangGraph solo dentro de `infrastructure/ai/` cuando se añadan.
- Bootstrap (issue de esqueleto): carpetas de capa vacías, sin código browser/CDP ni lógica de `HumanPacer`.

## Framework

| Ruta impuesta | Rol | Restricción |
| --- | --- | --- |
| `pyproject.toml` | Build | uv, Python 3.13 |
| `playwright` (dependencia) | Platform | Uso posterior solo desde `infrastructure/browser/` |
| `jupyter` (dependencia) | Herramientas de presentación | Solo notebooks |

## Intensidad y organización

- Intensidad: `job_helper`: completa (dominio, aplicación e infraestructura separados).
- Organización: por capa bajo `src/job_helper/`.
- Nombres: módulos en snake_case; tipos en PascalCase cuando existan.
- Unidades: un caso de uso por módulo cuando se implemente.

## Estilo de los casos de uso

Funciones o clases fábrica en `application/`; el estilo se fija cuando llegue el primer caso de uso.

## Errores de dominio

- Entrega: excepciones de Python (por defecto).
- Catálogo: en `domain/` cuando existan reglas de negocio.
- Fuera del dominio: registros y mensajes del notebook en presentación.

## Verificación de fronteras

- Herramienta: **Ruff** (lint y base de higiene de imports).
- Comando: `uv run ruff check`

Reglas de imports entre capas (revisión manual hasta añadir un comprobador dedicado):

- `domain` no importa `application`, `infrastructure` ni `playwright`.
- `application` no importa implementaciones de `infrastructure` (solo protocolos de puertos).
- `infrastructure/ai` es el único sitio para imports de LangChain/LangGraph (futuro).
- Los notebooks no importan `infrastructure` directamente; usan `composition.py`.

## Excepciones y decisiones

| Fecha | Regla | Decisión | Motivo |
| --- | --- | --- | --- |
| 2026-12-01 | Ubicación de LangGraph | Solo `infrastructure/ai/` | Dominio y aplicación sin frameworks de LLM |
| 2026-12-01 | Bootstrap | Carpetas `browser/` vacías | CDP/LinkedIn en una issue posterior |