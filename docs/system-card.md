<!-- setup-compliance sha256=492b3a8693ff00ccfd4be8962fa032cccf19db6feb985f33a3dd49bc9cebe3e9 -->
# System card

Fecha: 2026-12-03.

## Descripción del sistema

job-helper corre en Windows local. Python 3.13 gestionado con uv; paquete `job_helper` en capas (`domain`, `application`, `infrastructure`, notebooks). v1 ofrece plantillas de perfil/criterios, sesión de Chrome con Playwright, pausas humanas, freno de ejecución y recogida de ofertas: listar tarjetas y abrir fichas mediante el puerto `OfferSource`. El proveedor de IA está pendiente de decisión; LangChain y LangGraph quedan en `infrastructure/ai/` según `docs/ARCHITECTURE.md`. Mem0, Qdrant y SQLite están previstos, no implementados.

Fuente: README.md; pyproject.toml; docs/ARCHITECTURE.md

## Uso previsto y fuera de uso

- **Uso previsto:** Una persona filtra y prioriza ofertas de empleo en su propio PC.
- **Usuarios:** Titular del repositorio (uso personal).
- **Fuera de uso:** SaaS multiusuario, decisiones automatizadas sobre candidatos ajenos, almacenamiento centralizado de CVs.

Fuente: docs/CONSTITUTION.md; entrevista (2026-12-03)

## Modelos y datos

Dependencias actuales: Playwright, Jupyter, Pydantic. Sin pesos propios en el repo; el proveedor de modelos está pendiente de decisión. Datos de entrenamiento: no hay dataset propio versionado.

Fuente: pyproject.toml; setup-compliance detect (2026-12-03)

> **Hueco:** Proveedor de IA, modelo y despliegue pendientes de decisión; no hay nombres de modelos fijados.

## Evaluación

Pruebas: `uv run pytest`. Fronteras: `uv run lint-imports`. La titular valida manualmente la lista diaria de ofertas. Sin registro local de trazas (Langfuse) activo.

Fuente: README.md; tests/test_import.py

## Limitaciones y riesgos

Listado limitado a 0–5 ofertas; la recogida de ofertas ya está en código y la IA aún no está integrada. `fit_threshold` va de 0 a 100 y el cupo se comprueba antes de navegar y se consume solo tras el éxito; si el cupo se agota después de haber procesado ofertas, `collect_offers` lanza `OfferCollectionQuotaExceeded` con el progreso parcial. El adaptador de LinkedIn valida URLs de ficha (HTTPS, host y ruta `/jobs/view/{id}`) antes y después de navegar; el parser HTML (`offer_page_parse.py`) espera atributos `data-*` documentados en su cabecera y **no** está validado contra el DOM real de LinkedIn (solo fixtures ficticios). Clasificación AI Act en `docs/ai-act.md`; privacidad en `docs/dpia.md`; amenazas en `docs/security.md`.

Fuente: docs/CONSTITUTION.md; docs/ai-act.md; docs/dpia.md; docs/security.md

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
