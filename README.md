# job helper

Copyright (C) 2026 Esther Patiño

Licencia [GNU General Public License v3.0](LICENSE).

Ayuda personal para buscar empleo en tu PC con Windows. La primera funcionalidad es una lista diaria de hasta cinco ofertas de LinkedIn que mejor encajan con tu perfil: Python local, Playwright con Chrome (más adelante), Ollama local y un notebook Jupyter.

## Requisitos

- [uv](https://docs.astral.sh/uv/)
- Python **3.13** (ver `.python-version`)
- Google Chrome (para Playwright por CDP, más adelante)
- [Ollama](https://ollama.com/) en Windows, instalación nativa (sin Docker): el modelo de IA corre en `localhost` en tu PC

## Instalación

```powershell
uv sync
```

## Perfil y criterios

En el repositorio solo hay plantillas con datos ficticios:

- `profile.md` — texto libre para el modelo.
- `criteria.yaml` — criterios estructurados para el script (validación vía `load_criteria`).

Desde la raíz del proyecto, en PowerShell:

```powershell
Copy-Item profile.example.md profile.md
Copy-Item criteria.example.yaml criteria.yaml
```

`.gitignore` deja fuera `profile.md` y `criteria.yaml`. No subas tus datos reales al repositorio.

Validación de criterios:

```powershell
uv run python -c "from pathlib import Path; from job_helper.infrastructure.storage.criteria_loader import load_criteria; load_criteria(Path('criteria.example.yaml'))"
```

## IA local (Ollama)

Decisión del proyecto: **Ollama en Windows sin contenedor Docker**. Menos capas en una herramienta personal de un solo usuario; Playwright seguirá usando Chrome instalado en el sistema. El código que llame al modelo vivirá en `src/job_helper/infrastructure/ai/` cuando exista.

## Tests y lint

```powershell
uv run pytest
uv run ruff check
uv run ruff format --check
uv run lint-imports
```

Mapa de capas y reglas: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).