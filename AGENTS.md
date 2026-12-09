# job-helper

Herramienta personal en Windows para acotar la búsqueda de empleo con Python local.

Objetivo, alcance y principios: [docs/CONSTITUTION.md](docs/CONSTITUTION.md).

## Documentos

- [README.md](README.md): visión del producto v1, inicio rápido (Windows), modos notebook/terminal, Groq, cartas y CV adaptado bajo demanda, enlaces al resto de docs.
- [docs/CONSTITUTION.md](docs/CONSTITUTION.md): objetivo, alcance y principios del proyecto.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): capas, módulos y fronteras import-linter.
- [docs/ai-act.md](docs/ai-act.md): clasificación orientativa según el AI Act.
- [docs/dpia.md](docs/dpia.md): evaluación de impacto en privacidad (base orientativa).
- [docs/security.md](docs/security.md): activos, amenazas y mitigaciones.
- [docs/system-card.md](docs/system-card.md): ficha del sistema y límites de uso.

## Comandos

```powershell
uv sync
uv run pytest
uv run ruff check
uv run ruff format --check
uv run lint-imports
```

## Cómo se trabaja

Modo **simple** (`.delivery-workflow.yml`): una tarea abierta a la vez en la rama `staging`; pull request hacia `main` sin draft; fusionar con merge commit cuando la tarea esté lista.

## Idioma

Documentación e issues en español. Títulos de issue y mensajes de commit en inglés con conventional commits.
