# Comandos del proyecto

Comandos habituales desde la raíz del repositorio (Windows / PowerShell). El entorno se gestiona con [uv](https://docs.astral.sh/uv/).

## Entorno e instalación

```powershell
uv sync
uv run playwright install chromium
```

## Calidad de código

```powershell
uv run pytest
uv run ruff check
uv run ruff format --check
uv run lint-imports
```

Formatear sin comprobar:

```powershell
uv run ruff format
```

## Jupyter

```powershell
uv run jupyter notebook
```

Con variables de `.env` (Groq, Qdrant, tokens del flujo de agentes):

```powershell
uv run --env-file .env jupyter notebook
```

## Mem0 y Qdrant (opcional)

```powershell
docker compose up -d qdrant
docker compose ps qdrant
curl http://localhost:6333/healthz
docker compose stop qdrant
```

## Pre-commit (opcional)

Evita commitear notebooks con salidas guardadas:

```powershell
uv run pre-commit install
```