# Job-Helper

Copyright (C) 2026 Esther Patiño — Licencia [GNU General Public License v3.0](LICENSE).

**Job-Helper** es una herramienta personal que se ejecuta en tu PC con **Windows**. Te ayuda a **reducir el ruido** en la búsqueda de empleo: recoge ofertas según tus criterios, las **puntúa con reglas locales** (sin depender de un modelo para la cifra) y te presenta cada día una **selección de hasta cinco** que mejor encajan con tu perfil. Opcionalmente, **Groq** redacta una explicación breve, fortalezas y requisitos no cubiertos; en el **notebook** puedes generar **cartas y currículums adaptados bajo demanda** para las ofertas de esa selección que superan el umbral. **Tú** decides a qué ofertas aplicar y qué enviar.

No hay comando CLI empaquetado: el uso habitual es el notebook Jupyter o llamadas Python a `build_app()` (ver inicio rápido).

## Qué problema resuelve

Buscar empleo en portales implica revisar muchas ofertas repetidas, poco alineadas o ya vistas. Job-Helper centraliza en local:

- Criterios de búsqueda y exclusiones (`criteria.yaml`).
- Tu perfil profesional en texto libre (`profile.md`).
- Límites de volumen por ejecución (búsquedas y fichas abiertas).
- Un historial operativo en **SQLite** (qué ofertas ya se procesaron y con qué puntuación).

El resultado de cada pasada es una lista corta, ordenada por encaje, con detalle por dimensión y texto de apoyo si Groq está configurado.

## Funcionalidades (v1 implementadas)

| Área | Qué hace |
| --- | --- |
| Selección diaria | `build_app().run_daily_selection()` orquesta bloqueo, recogida, puntuación y tope de **5** ofertas por encima de `fit_threshold`. |
| Puntuación local | Entero 0–100 y seis dimensiones (`score_offer`); misma oferta y mismos datos → misma cifra. |
| Explicaciones (opcional) | Groq solo redacta; no altera la puntuación. Estados en informe y SQLite: `(sin evaluar)`, `(descartada por validación)`, `(ninguno)` o texto válido. |
| Documentos de candidatura (opcional) | Bajo demanda en el notebook si Groq está configurado: paquete carta + CV para ofertas con puntuación ≥ `fit_threshold`. Escribe `cover-letter.md`, `cv.md` y `cv.pdf` en `data/offers/{id}/` (o `data/notebook-prueba/offers/` en prueba). El modelo de CV es `cv.md` en habitual y `cv.example.md` en prueba; el PDF lo dibuja ReportLab. Sigue el workspace de carta por oferta (borrador en sesión; exportar escribe `cover-letter.md` en la carpeta de la oferta). No envía candidaturas ni cambia puntuaciones. |
| Exclusiones y cupos | Las ofertas excluidas se registran en SQLite (sin abrir ficha) y se omiten en ejecuciones posteriores mientras no cambien las exclusiones en `criteria.yaml`. |
| Concurrencia y recuperación | Un `run.lock` (bloqueo exclusivo de fichero) evita dos procesos sobre el mismo `data/`. La recuperación vive en SQLite; solo se sustituye cuando hay una selección nueva guardada con éxito. El JSON se regenera desde SQLite. `DailySelectionIncompleteError` conserva la selección calculada si falla el cierre. |
| Fuentes de ofertas | **LinkedIn** (Chrome + Playwright) o **ficheros JSON** de prueba (sin red). |
| Seguridad de ejecución | Pausas humanas, detección de riesgo, fichero `data/run-block` y registro en `data/runs.jsonl`. |
| Persistencia | SQLite obligatorio para estado; Mem0 + Qdrant opcionales como memoria auxiliar. |
| Interfaz Jupyter | Notebook `notebooks/daily_shortlist.ipynb`: comprobación de entorno, modos prueba/habitual, tarjetas visuales y resumen de la selección. |

Detalle de capas y módulos: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Tecnologías

| Tecnología | Finalidad en Job-Helper |
| --- | --- |
| **Python 3.13** + **uv** | Lenguaje y gestión del entorno. |
| **Pydantic** | Modelos de dominio y validación de `criteria.yaml`. |
| **Playwright** | Conexión CDP a Chrome para el adaptador de LinkedIn. |
| **SQLite** | Estado operativo: ids, puntuaciones, explicaciones y motivos; columna `offer_snapshot` (JSON de la oferta, con descripción) para re-puntuar sin reabrir LinkedIn; tabla `daily_selection_recovery` para la shortlist. No guarda el contacto visible en la ficha de LinkedIn. |
| **Groq** (opcional) | API de chat para explicaciones de encaje y, bajo demanda en el notebook, cartas y currículums adaptados. |
| **ReportLab** | PDF del CV adaptado con plantilla fija; solo se importa en `infrastructure/storage/`. |
| **Mem0** + **FastEmbed** (opcional) | Memoria semántica auxiliar en local; embeddings sin clave de API. |
| **Qdrant** en Docker (opcional) | Almacén vectorial que usa Mem0. |
| **Jupyter Notebook** | Interfaz principal (`uv run jupyter notebook`); clásico, sin JupyterLab. |
| **pytest**, **ruff**, **import-linter** | Pruebas y calidad en local. |

## Cómo funciona (visión general)

```mermaid
flowchart LR
  subgraph local [Tu PC]
    PC[profile.md y criteria.yaml]
    APP[build_app / run_daily_selection]
    RULES[score_offer reglas locales]
    SQL[(SQLite y snapshots)]
    NB[Notebook]
    OUT[0 a 5 ofertas + informe]
    PC --> APP
    APP --> RULES
    RULES --> SQL
    APP --> OUT
    NB -.-> OUT
  end
  subgraph opt [Opcional Groq]
    GROQ_FIT[Explicación de encaje]
    GROQ_CL[Carta y CV bajo demanda]
    MEM[Mem0 + Qdrant]
  end
  subgraph src [Fuentes de ofertas]
    LI[LinkedIn con tu sesión]
    FILE[JSON de prueba sin red]
  end
  APP --> LI
  APP --> FILE
  APP -.-> GROQ_FIT
  APP -.-> MEM
  NB -.-> GROQ_CL
```

## Requisitos

- [uv](https://docs.astral.sh/uv/) y Python **3.13** (`.python-version`)
- Para modo **LinkedIn**: **Google Chrome** instalado
- Opcional: claves **Groq** (`GROQ_API_KEY`, `GROQ_MODEL`), **Docker** + **Qdrant** (`QDRANT_URL`) para Mem0

Sin Groq y sin Mem0 la selección diaria funciona si SQLite está operativo.

## Arranque

Desde la raíz del proyecto (Windows / PowerShell):

### Dependencias

```powershell
cd ruta\a\Job-Helper
uv sync
uv run playwright install chromium
```

### Perfil y criterios

```powershell
Copy-Item profile.example.md profile.md
Copy-Item criteria.example.yaml criteria.yaml
Copy-Item cv.example.md cv.md
```

`profile.md`, `criteria.yaml` y `cv.md` están en `.gitignore`. Comprueba que los criterios cargan:

```powershell
uv run python -c "from pathlib import Path; from job_helper.infrastructure.storage.criteria import load_criteria; load_criteria(Path('criteria.example.yaml'))"
```

### Variables de entorno (opcional)

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

| Variable | Uso |
| --- | --- |
| `GROQ_API_KEY`, `GROQ_MODEL` | Explicaciones de encaje y generación de cartas y CV (notebook) |
| `QDRANT_URL` | URL del servidor Qdrant (por defecto `http://localhost:6333`) |

### Jupyter

```powershell
uv run jupyter notebook
```

Abre `notebooks/daily_shortlist.ipynb` y ejecuta las celdas en orden.

Uso diario (modos prueba y habitual, LinkedIn, terminal, Groq, privacidad): [docs/USAGE.md](docs/USAGE.md). Comandos de calidad y Docker: [docs/COMMANDS.md](docs/COMMANDS.md).

## Cuando algo falla

| Síntoma | Qué comprobar |
| --- | --- |
| `RunBlockedError` / ejecución bloqueada | Existe `data/run-block`; revisa LinkedIn y bórralo si procede. |
| No hay sesión de LinkedIn | Cookie `li_at` válida; primer login con Chrome dedicado. |
| Sin explicaciones Groq | `GROQ_API_KEY` y `GROQ_MODEL` en `.env`. |
| El notebook no arranca | `uv sync`; ejecutar desde la raíz del proyecto. |

Tabla completa: [docs/USAGE.md#resolución-de-problemas](docs/USAGE.md#resolución-de-problemas).

## Documentación

| Documento | Contenido |
| --- | --- |
| [docs/USAGE.md](docs/USAGE.md) | Uso diario: notebook, terminal, LinkedIn, Groq, privacidad |
| [docs/COMMANDS.md](docs/COMMANDS.md) | `uv`, pytest, ruff, lint-imports, Jupyter, Qdrant |
| [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md) | Flujo de contribución y comprobaciones |
| [docs/CONSTITUTION.md](docs/CONSTITUTION.md) | Objetivo, alcance y principios |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Capas, flujo de selección diaria, puntuación, Chrome |
| [docs/system-card.md](docs/system-card.md) | Ficha del sistema y límites de uso |
| [docs/security.md](docs/security.md) | Activos, amenazas y mitigaciones |
| [docs/dpia.md](docs/dpia.md) | Evaluación orientativa de privacidad (RGPD) |
| [docs/ai-act.md](docs/ai-act.md) | Clasificación orientativa AI Act |
| [AGENTS.md](AGENTS.md) | Guía breve para agentes |
| [NOTICE](NOTICE) | Copyright y URL del repositorio |

## Desarrollo con agentes

- [AGENTS.md](AGENTS.md): documentos del repo y convenciones.
- Paquete de agentes en `apm.yml` (APM / delivery-workflow).
- Modo **simple**: una tarea cada vez en la rama **`staging`**; pull request hacia `main` (ver [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md)).
- Calidad antes de fusionar: [docs/COMMANDS.md](docs/COMMANDS.md).