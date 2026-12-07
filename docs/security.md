<!-- setup-compliance sha256=a8b12f581cb86d6dd7710d2d36ffb2c580aa3e4e1c323c1f2eacb3a158fa224e -->
# Threat model

Fecha: 2026-12-05.

## Activos

| Activo | Dónde está | Por qué importa |
| --- | --- | --- |
| `profile.md`, `criteria.yaml` | PC local (gitignore) | Datos personales de búsqueda de empleo |
| Sesión de Chrome / Playwright | Navegador local | Acceso a LinkedIn |
| Ofertas listadas y abiertas | Memoria del proceso | Tarjetas y fichas de LinkedIn; el contacto visible en ficha no se persiste |
| Plantillas y código | Repositorio git | Integridad del producto |
| Clave Groq (`GROQ_API_KEY`) y modelo (`GROQ_MODEL`) | `.env` local (gitignore) | Acceso a la API de explicación y cartas en notebook |
| Cartas exportadas a Markdown | `data/cover-letters/` o `data/notebook-prueba/cover-letters/` (solo tras exportación explícita) | Texto generado con Groq; la titular controla copia y envío |
| Puntuaciones SQLite | `data/offer-scores.sqlite` (gitignore) | Ids, puntuación, explicación, motivos y `offer_snapshot` JSON (incluye descripción de oferta); sin contacto de ficha LinkedIn |
| Mem0 local | `data/qdrant-storage`, `data/mem0-history.db`, `data/huggingface` (gitignore) | Memoria auxiliar; Qdrant en Docker; telemetría Mem0 desactivada antes del import |
| Groq (API de chat) | Servicio externo | Dos flujos: explicación (perfil redactado, rúbrica, puntuación local, oferta parcial) y carta (saneamiento reforzado, sin salario en payload de carta); no puntúa ni envía candidaturas |

Fuente: README.md; .gitignore; pyproject.toml; `.env.example`

## Actores

| Actor | Acceso | Motivación |
| --- | --- | --- |
| Titular (Esther) | Admin del PC | Usar la herramienta |
| Terceros en red | Remoto | Acceso indebido si expone servicios |
| Proveedores web (LinkedIn) | Sesión del navegador | Automatización con cuenta personal; sin relación contractual ni aval del portal |
| Groq | API remota | Trata perfil y texto de oferta para explicar y, si la titular lo pide en el notebook, para cartas |

Fuente: docs/CONSTITUTION.md; README.md

## Amenazas y mitigaciones

| Id | Amenaza | Activo | Mitigación |
| --- | --- | --- | --- |
| T-01 | Inyección de instrucciones en prompts | Groq | Separación en `infrastructure/ai/`; revisión humana de salidas |
| T-02 | Fuga de datos por respuestas del modelo | Perfil | El único destino externo es Groq; no se envían datos de contacto; mensajes de error sin clave ni perfil completo |
| T-03 | Envenenamiento de datos en criterios | criteria.yaml | Validación Pydantic prevista; plantilla versionada |
| T-04 | Commit accidental de datos reales | Perfil | `.gitignore` y revisión pre-commit |
| T-05 | Robo de sesión de navegador | Chrome | Uso solo en máquina personal; sin compartir perfil de usuario |
| T-06 | Persistencia involuntaria de contacto de la ficha | Ofertas | El contacto visible en la ficha solo vive en memoria del proceso; no se escribe en `runs.jsonl`, en ficheros versionados ni se envía a modelos |
| T-07 | Envío de perfil y texto de oferta a Groq | Perfil y ofertas | Groq único destino de IA; payloads distintos (`groq_fit_model` vs `groq_cover_letter`) con redacción heurística de contacto/PII, sin garantía de anonimización absoluta; SQLite guarda snapshots con descripción; carta en disco solo al exportar; `GROQ_API_KEY` en `.env` ignorado |

Fuente: docs/ARCHITECTURE.md; docs/dpia.md; .gitignore; `.env.example`

## Riesgo residual

Automatización de LinkedIn (sin aval del portal) y puntuación por reglas locales ya en código. Groq explica y redacta cartas de forma opcional. SQLite guarda snapshots de oferta con descripción para recuperación; no guarda contacto de ficha. La titular acepta el riesgo de enviar perfil y texto de oferta a Groq en entorno personal, con saneamientos limitados.

Fuente: `src/job_helper/infrastructure/ai/groq_fit_model.py`; `src/job_helper/infrastructure/ai/groq_cover_letter.py`; `src/job_helper/infrastructure/storage/offer_score_sqlite.py`

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
