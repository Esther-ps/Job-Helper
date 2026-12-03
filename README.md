# job helper

Copyright (C) 2026 Esther Patiño

Licencia [GNU General Public License v3.0](LICENSE).

Ayuda personal para buscar empleo en tu PC con Windows. La primera funcionalidad es una lista diaria de hasta cinco ofertas de LinkedIn que mejor encajan con tu perfil: Python local, Playwright con Chrome (más adelante), Ollama local y un notebook Jupyter.

## Requisitos

- [uv](https://docs.astral.sh/uv/)
- Python **3.13** (ver `.python-version`)
- Google Chrome (para Playwright por CDP, más adelante)

## Instalación

```powershell
uv sync
```

## Perfil y criterios

En el repositorio solo hay plantillas con datos ficticios:

- Copia `profile.example.md` a `profile.md` y rellénala en local (texto libre para el modelo).
- Copia `criteria.example.yaml` a `criteria.yaml` y rellénala en local (criterios estructurados para el script). El paquete valida ese fichero con `job_helper.infrastructure.storage.criteria_loader.load_criteria`.

`.gitignore` deja fuera `profile.md` y `criteria.yaml`. No subas tus datos reales al repositorio.

## Tests y lint

```powershell
uv run pytest
uv run ruff check
uv run ruff format --check
uv run lint-imports
```

Mapa de capas y reglas: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).