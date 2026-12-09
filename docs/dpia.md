<!-- setup-compliance sha256=f4fa594df9d831d627bfeb7320a9b3220a44caf2d4e973fe5d787fe2175d152a -->
# Evaluación de impacto en la protección de datos (DPIA)

Reglamento (UE) 2016/679, art. 35. Fecha: 2026-12-09.

## Datos del proyecto

- **Rol en el tratamiento:** responsable.
- **Interesados:** la persona que configura y usa el proyecto y las personas de terceros que aparecen en las ofertas leídas: reclutadores y equipos de contratación. Las ofertas públicas que los mencionan se tratan como datos personales de terceros (consulta legal respondida el 2026-12-02). No se tratan datos de menores de 14 años.
- **Categorías especiales:** No se tratan categorías del art. 9 RGPD en esta entrega.
- **Estado de la DPIA:** Esta entrega documenta la recogida de ofertas, la puntuación local, el envío a Groq de perfil, texto de oferta y cuerpo de currículum (sin bloque de contacto) para explicar encaje y para generar bajo demanda cartas y CV adaptados en el notebook (DP-14; RGPD 35).

Fuente: docs/CONSTITUTION.md (sin sección «Datos personales»); `src/job_helper/application/offer_collection.py`; `src/job_helper/infrastructure/ai/groq_fit_model.py`; `src/job_helper/infrastructure/ai/groq_cover_letter.py`; `src/job_helper/infrastructure/ai/groq_adapted_cv.py`

> **Hueco:** La constitución no declara datos personales; la titular debe fijar el rol y la base jurídica definitiva antes de tratar datos reales de candidatura.

## 1. Descripción del tratamiento y sus fines

Ayuda personal a buscar empleo: la titular copia plantillas a `profile.md`, `criteria.yaml` y `cv.md` en local (ignorados por git), rellena perfil libre, criterios estructurados y currículum modelo. `run_daily_offer_selection` (expuesto vía `build_app`) carga perfil y criterios, ejecuta `collect_offers` con `seen_ids=score_store.seen_ids()` y luego `score_offers` en el PC con `score_offer`; solo SQLite decide qué ids ya se procesaron (Mem0 es memoria auxiliar). **Explicación Groq:** perfil con `redact_contact_text`, rúbrica y preferencias, puntuación y dimensiones locales, y campos de oferta seleccionados (descripción incluida, textos con redacción de contacto). **Carta Groq:** perfil y preferencias con `sanitize_text_for_cover_letter_prompt`, oferta saneada, plantilla acotada, cuerpo del CV modelo sin contacto, idioma y `fit_hints` opcionales; comprobación previa `assert_prompt_payload_has_no_forbidden_pii` y filtro de salida `cover_letter_output_has_forbidden_pii`. **CV Groq:** mismo saneamiento sobre el cuerpo del modelo (sin nombre, teléfonos, correos, URLs personales ni fotografía); tras validar (`generated_document_checks`), `generate_adapted_cv` fusiona identidad y contacto locales. Los saneamientos son heurísticos; no aseguran anonimización completa. El lote `generate_offer_documents` escribe bajo `data/offers/{id}/` (o `data/notebook-prueba/offers/` en prueba). El workspace de carta guarda el borrador en sesión hasta exportar a `cover-letter.md` en esa carpeta. No se envía a portales ni se escribe en SQLite. El contacto visible en ficha de LinkedIn no se modela en `JobOffer`. Finalidad: puntuación local, texto de apoyo y documentos de candidatura; la titular decide envíos. SQLite (`data/offer-scores.sqlite`) guarda estado operativo y `offer_snapshot` (JSON de `JobOffer`, con descripción) para recuperación y re-puntuación; `daily_selection_recovery` serializa la shortlist. Mem0 (Qdrant en Docker, historial local) guarda resúmenes de encaje sin descripción íntegra. Groq es el único destino externo cuando la titular activa explicación, carta o CV. Para borrar copias locales se eliminan a mano esos caminos o la carpeta `data/`.

Fuente: README.md; .gitignore; profile.example.md; `src/job_helper/infrastructure/ai/groq_fit_model.py`

## 2. Necesidad y proporcionalidad

Minimización: plantillas en el repo con datos ficticios (`profile.example.md`, `cv.example.md`); el contacto visible en la ficha no se guarda; Groq no recibe el bloque de contacto ni la foto del CV. SQLite persiste ids, puntuación, explicaciones y motivos, más `offer_snapshot` (oferta completa serializada, con descripción) para no reabrir LinkedIn. Mem0 persiste texto resumido de encaje sin descripción íntegra de la oferta. Conservación: local bajo control de la titular (`data/offers/` para carta, CV Markdown y PDF), más envíos opcionales a Groq (explicación, carta y CV con saneamientos distintos); FastEmbed sin API; sin backup en el repositorio.

Fuente: README.md; docs/CONSTITUTION.md, sección «Principios»; `src/job_helper/application/offer_collection.py`

> **Nota DP-02 (RGPD 6):** la base jurídica orientativa es el interés legítimo de la titular en su búsqueda laboral personal. Queda pendiente de confirmación: la constitución no declara datos personales y no se amplía en esta entrega.

## 3. Riesgos para los derechos de los interesados

| Riesgo | Probabilidad | Gravedad | Ítem y artículo |
| --- | --- | --- | --- |
| Filtración de perfil real al remoto git | Media | Alta | DP-01; art. 5 RGPD; DP-11; art. 32 RGPD |
| Exposición de sesión de navegador al automatizar LinkedIn | Media | Media | DP-11; art. 32 RGPD |
| Recogida automatizada de ofertas de terceros | Media | Media | DP-14; art. 35 RGPD |
| Inferencias de Groq sobre perfil y ofertas | Media | Media | DP-08; art. 22 (revisar si aplica) |
| Envío de perfil y texto de oferta a Groq | Media | Media | DP-10; RGPD 28 |
| Cartas y currículums adaptados generados con Groq | Media | Media | DP-10; RGPD 28 |

Fuente: docs/CONSTITUTION.md; docs/security.md

> **Nota DP-14 (RGPD 35):** las reglas locales puntúan el encaje; Groq redacta texto de apoyo, cartas y CV adaptados bajo demanda. No hay decisión automatizada sobre terceros ni sobre candidaturas. La titular acepta el riesgo en entorno personal. Revisar esta evaluación si cambia el proveedor o si se envían más campos.

## 4. Medidas previstas

| Riesgo | Medida | Estado |
| --- | --- | --- |
| Filtración git | `profile.md`, `criteria.yaml`, `cv.md` y fotos en `.gitignore`; revisión antes de commit | Hecha en repo |
| Sesión navegador | Uso local de Chrome; sin credenciales en git | Parcial |
| Recogida automatizada | `run_daily_offer_selection` / `collect_offers` con `seen_ids=score_store.seen_ids()`, exclusiones y cupos; contacto de ficha no persistido | Hecha en código |
| Inferencias modelo | Humano decide candidaturas; puntuación, umbral y orden locales; selección diaria 0–5 vía `run_daily_offer_selection` | Hecha en código |
| Envío a Groq | Payload distinto para explicación (puntuación + rúbrica), carta y CV (saneamiento reforzado + `fit_hints`; CV sin contacto ni foto); clave en `.env` ignorado; SQLite con snapshots con descripción; documentos en `data/offers/` | Hecha en código |

Fuente: .gitignore; docs/CONSTITUTION.md; `src/job_helper/application/offer_collection.py`

## Registro local de trazas

- **Monitoreo local de trazas:**
- **Dónde se guardan:**
- **Retención documentada:**
- **Ámbito y acceso:**

Fuente: README.md; pyproject.toml (sin Langfuse)

> **Hueco:** No hay Langfuse ni otro registro local activo (`traceMonitoring` ausente en detect).

## Revisión

La titular del proyecto revisa esta evaluación al declarar datos personales en la constitución, al cambiar de proveedor de IA o al enviar más categorías de datos. Esta entrega documenta la puntuación local, el envío a Groq para explicar y para cartas y CV bajo demanda, y la persistencia local en `data/offers/` sin ampliar la constitución.

Fuente: docs/CONSTITUTION.md; `src/job_helper/infrastructure/ai/groq_fit_model.py`

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
