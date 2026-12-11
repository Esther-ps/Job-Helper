# Cómo contribuir a Job-Helper

## Contexto

**Job-Helper** es una herramienta personal en local para acotar la búsqueda de empleo. No es un producto multiusuario; el flujo está pensado para una persona que desarrolla en su propia copia.

- [README.md](../README.md): visión, arranque y enlaces.
- [AGENTS.md](../AGENTS.md): guía breve para agentes y convenciones del repo.
- [docs/CONSTITUTION.md](CONSTITUTION.md): objetivo, alcance y principios.

## Reglas que no se rompen

- Toda entrega de código va ligada a una **issue** en GitHub.
- Trabaja en la rama **`staging`** (modo simple): una tarea abierta cada vez hasta fusionar su pull request hacia `main`.
- **No** subas datos personales: `profile.md`, `criteria.yaml`, `cv.md`, `.env` y `data/` están en `.gitignore`.
- Documentación e issues en **español**; títulos de issue y mensajes de **commit** en inglés con [Conventional Commits](https://www.conventionalcommits.org/).

## Qué cambios se aceptan

- Correcciones de bugs, mejoras acotadas al objetivo del proyecto, documentación y tests.
- Cambios que amplían fuentes de ofertas, tratamiento de datos personales o arquitectura deben quedar reflejados en la issue y, cuando toque, en `docs/CONSTITUTION.md`, `docs/ARCHITECTURE.md` o la documentación de compliance.

## Flujo de trabajo

1. Abre o toma una issue (tipo `feat`, `fix`, `docs`, etc.).
2. Asegúrate de estar en `staging` actualizada (`git pull origin staging`).
3. Commit de apertura opcional: `chore: open #N`.
4. Implementa el cambio; commitea solo los ficheros del trozo.
5. Abre o actualiza la pull request de `staging` → `main` con `Closes #N` en el cuerpo.
6. Cuando los checks pasen, **fusiona con merge commit** para que `staging` no diverja de `main`.

## Comprobaciones antes de pedir revisión

Ejecuta los comandos de [docs/COMMANDS.md](COMMANDS.md). Como mínimo:

```powershell
uv run pytest
uv run ruff check
uv run ruff format --check
uv run lint-imports
```

Si tocas un notebook, limpia salidas antes del commit (`Cell → All Output → Clear`) o usa el hook de pre-commit.

## Licencia

Al contribuir, aceptas que tu aportación se publica bajo la misma licencia que el proyecto ([LICENSE](../LICENSE), GPL-3.0). Conserva [NOTICE](../NOTICE) si reutilizas el código.