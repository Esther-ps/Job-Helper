# Constitución

## Objetivo

Herramienta personal en Windows que reduce el esfuerzo de buscar empleo. El éxito es una lista diaria pequeña (0–5) de ofertas alineadas con el perfil y los criterios que viven solo en el PC de la titular.

## Alcance

- Entra: código bajo `src/job_helper/` con arquitectura en capas; plantillas versionadas `profile.example.md` y `criteria.example.yaml`; notebook Jupyter; adaptador LinkedIn (Chrome + Playwright) y proveedores de IA opcionales (Groq) descritos en `docs/ARCHITECTURE.md`.
- Entra: calidad local con pytest, ruff e import-linter; cambios con issue y pull request en modo simple sobre `staging`.
- Queda fuera: servicio multiusuario o desplegado en la nube; subir `profile.md`, `criteria.yaml` o secretos al repositorio; ampliar el producto v1 sin issue; saltarse las fronteras de capas.

## Principios

- Los datos reales de perfil y criterios permanecen en local y en `.gitignore`; el repositorio solo lleva ejemplos ficticios.
- Las dependencias y el código respetan el mapa de capas y los contratos de `docs/ARCHITECTURE.md`; antes de fusionar código nuevo, `uv run lint-imports` debe pasar.
- Cada cambio mantiene la suite mínima: `uv run pytest`, `uv run ruff check` y `uv run ruff format --check`.
- La documentación para personas y agentes va en español; los títulos de issue y los commits siguen la convención del flujo (inglés en títulos de issue, commits convencionales).
