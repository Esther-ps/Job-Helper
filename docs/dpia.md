<!-- setup-compliance sha256=f4fa594df9d831d627bfeb7320a9b3220a44caf2d4e973fe5d787fe2175d152a -->
# Evaluación de impacto en la protección de datos (DPIA)

Reglamento (UE) 2016/679, art. 35. Fecha: 2026-12-05.

## Datos del proyecto

- **Rol en el tratamiento:** Pendiente de declaración por la titular; la constitución no tiene sección «Datos personales» y no se amplía en esta entrega.
- **Interesados:** Titular (perfil y criterios) y terceros visibles en las ofertas de LinkedIn que se listan y abren.
- **Categorías especiales:** No se tratan categorías del art. 9 RGPD en esta entrega.
- **Estado de la DPIA:** Sin evaluación formal aprobada. Esta entrega documenta la recogida de ofertas, la puntuación local, el envío a Groq de perfil y texto de oferta para explicar encaje y la generación bajo demanda de cartas de presentación en el notebook (DP-14; RGPD 35).

Fuente: docs/CONSTITUTION.md (sin sección «Datos personales»); `src/job_helper/application/offer_collection.py`; `src/job_helper/infrastructure/ai/groq_fit_model.py`; `src/job_helper/infrastructure/ai/groq_cover_letter.py`

> **Hueco:** La constitución no declara datos personales; la titular debe fijar el rol y la base jurídica definitiva antes de tratar datos reales de candidatura.

## 1. Descripción del tratamiento y sus fines

Ayuda personal a buscar empleo: la titular copia plantillas a `profile.md` y `criteria.yaml` en local (ignorados por git), rellena perfil libre y criterios estructurados. `run_daily_offer_selection` (expuesto vía `build_app`) carga perfil y criterios, ejecuta `collect_offers` con `seen_ids=score_store.seen_ids()` y luego `score_offers` en el PC con `score_offer`; solo SQLite decide qué ids ya se procesaron (Mem0 es memoria auxiliar). Groq recibe el texto de `profile.md`, la rúbrica y preferencias de `Criteria`, los campos de `JobOffer` (incluye la descripción) y la puntuación ya calculada, solo para redactar explicación; las respuestas se validan antes de guardarse. En el notebook, la titular puede pedir una carta de presentación por oferta ya seleccionada: `GroqCoverLetterGenerator` envía perfil, oferta y contexto de encaje; la salida se valida (idioma, PII) y se guarda en local bajo `data/` o `data/notebook-prueba/`; no se envía a portales ni se persiste en SQLite. No se envían datos de contacto (no hay ese campo en `JobOffer`) ni el almacén local. Finalidad: puntuación de encaje local, texto de apoyo y borrador de carta; la titular decide las candidaturas. SQLite vive en `data/offer-scores.sqlite` (incluye puntuación por dimensión); Mem0 usa Qdrant en Docker (`data/qdrant-storage`), `data/mem0-history.db` y caché `data/huggingface`, con FastEmbed local (sin API) y telemetría desactivada antes de cargar el SDK. El único destino externo de perfil y texto de oferta es Groq, cuando la titular activa explicaciones o genera una carta. Para borrar las copias locales se eliminan a mano esos caminos o la carpeta `data/`.

Fuente: README.md; .gitignore; profile.example.md; `src/job_helper/infrastructure/ai/groq_fit_model.py`

## 2. Necesidad y proporcionalidad

Minimización: plantillas en el repo con datos ficticios; el contacto visible en la ficha no se guarda. SQLite y Mem0 persisten `linkedin_id`, estado, puntuación y motivos; no persisten la descripción ni datos de contacto. Conservación: local bajo control de la titular, más el envío a Groq para explicar (opcional); FastEmbed sin API; sin backup en el repositorio.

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
| Cartas de presentación generadas con Groq | Media | Media | DP-10; RGPD 28 |

Fuente: docs/CONSTITUTION.md; docs/security.md

> **Nota DP-14 (RGPD 35):** las reglas locales puntúan el encaje; Groq redacta texto de apoyo. No hay decisión automatizada sobre terceros ni sobre candidaturas. La titular acepta el riesgo en entorno personal. Revisar esta evaluación si cambia el proveedor o si se envían más campos.

## 4. Medidas previstas

| Riesgo | Medida | Estado |
| --- | --- | --- |
| Filtración git | `profile.md` y `criteria.yaml` en `.gitignore`; revisión antes de commit | Hecha en repo |
| Sesión navegador | Uso local de Chrome; sin credenciales en git | Parcial |
| Recogida automatizada | `run_daily_offer_selection` / `collect_offers` con `seen_ids=score_store.seen_ids()`, exclusiones y cupos; contacto de ficha no persistido | Hecha en código |
| Inferencias modelo | Humano decide candidaturas; puntuación, umbral y orden locales; selección diaria 0–5 vía `run_daily_offer_selection` | Hecha en código |
| Envío a Groq | Perfil, criterios y campos de `JobOffer` para explicar o carta bajo demanda en notebook; clave en `.env` ignorado; Mem0 (FastEmbed) y SQLite locales sin descripción ni contacto; cartas exportadas solo en local | Hecha en código |

Fuente: .gitignore; docs/CONSTITUTION.md; `src/job_helper/application/offer_collection.py`

## Registro local de trazas

- **Monitoreo local de trazas:**
- **Dónde se guardan:**
- **Retención documentada:**
- **Ámbito y acceso:**

Fuente: README.md; pyproject.toml (sin Langfuse)

> **Hueco:** No hay Langfuse ni otro registro local activo (`traceMonitoring` ausente en detect).

## Revisión

La titular del proyecto revisa esta evaluación al declarar datos personales en la constitución, al cambiar de proveedor de IA o al enviar más categorías de datos. Esta entrega documenta la puntuación local, el envío a Groq para explicar y para cartas bajo demanda, y la persistencia local sin ampliar la constitución.

Fuente: docs/CONSTITUTION.md; `src/job_helper/infrastructure/ai/groq_fit_model.py`

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
