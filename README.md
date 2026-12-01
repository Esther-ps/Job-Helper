# job helper

Copyright (C) 2026 Esther Patiño

Licencia [GNU General Public License v3.0](LICENSE).

Ayuda personal para buscar empleo en tu PC con Windows. La primera funcionalidad es una lista diaria de hasta cinco ofertas de LinkedIn que mejor encajan con tu perfil: Python local, Playwright con Chrome (más adelante), Ollama en Docker y un notebook Jupyter.

## Requisitos

- [uv](https://docs.astral.sh/uv/)
- Python **3.13** (ver `.python-version`)
- Docker Desktop en Windows (para Ollama, más adelante)
- Google Chrome (para Playwright por CDP, más adelante)

## Instalación

```powershell
uv sync
```

## Tests y lint

```powershell
uv run pytest
uv run ruff check
```

Mapa de capas y reglas: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).