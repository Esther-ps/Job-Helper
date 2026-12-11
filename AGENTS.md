# job-helper

Herramienta personal en Windows para acotar la búsqueda de empleo con Python local.

Objetivo, alcance y principios: [docs/CONSTITUTION.md](docs/CONSTITUTION.md).

## Documentos

- [README.md](README.md): visión del producto v1, requisitos, arranque y enlaces al resto de docs.
- [docs/USAGE.md](docs/USAGE.md): uso diario (notebook, terminal, LinkedIn, Groq, privacidad).
- [docs/COMMANDS.md](docs/COMMANDS.md): comandos `uv`, calidad, Jupyter y Qdrant.
- [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md): flujo de trabajo en `staging` y comprobaciones.
- [docs/CONSTITUTION.md](docs/CONSTITUTION.md): objetivo, alcance y principios del proyecto.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): capas, módulos y fronteras import-linter.
- [docs/ai-act.md](docs/ai-act.md): clasificación orientativa según el AI Act.
- [docs/dpia.md](docs/dpia.md): evaluación de impacto en privacidad (base orientativa).
- [docs/security.md](docs/security.md): activos, amenazas y mitigaciones.
- [docs/system-card.md](docs/system-card.md): ficha del sistema y límites de uso.
- [NOTICE](NOTICE): copyright y URL del repositorio.

## Comandos

Ver [docs/COMMANDS.md](docs/COMMANDS.md). Mínimo antes de fusionar:

```powershell
uv run pytest
uv run ruff check
uv run ruff format --check
uv run lint-imports
```

## Cómo se trabaja

Modo **simple** (`.delivery-workflow.yml`): una tarea abierta a la vez en la rama `staging`; pull request hacia `main` sin draft; fusionar con merge commit cuando la tarea esté lista.

## Idioma

Documentación e issues en español. Títulos de issue y mensajes de commit en inglés con conventional commits.
