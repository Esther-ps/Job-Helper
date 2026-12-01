# job helper

Copyright (C) 2026 Esther Patiño

Licensed under the [GNU General Public License v3.0](LICENSE).

Personal help for job search on your Windows PC. The first feature is a daily shortlist of up to five LinkedIn offers that best match your profile, using local Python, Playwright with Chrome (later), Ollama in Docker, and a Jupyter notebook.

## Requirements

- [uv](https://docs.astral.sh/uv/)
- Python **3.13** (see `.python-version`)
- Docker Desktop on Windows (for Ollama, later)
- Google Chrome (for Playwright CDP, later)

## Setup

```powershell
uv sync
```

## Tests and lint

```powershell
uv run pytest
uv run ruff check
```

Architecture and layer rules: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).