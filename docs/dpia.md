<!-- setup-compliance sha256=f4fa594df9d831d627bfeb7320a9b3220a44caf2d4e973fe5d787fe2175d152a -->
# Evaluación de impacto en la protección de datos (DPIA)

Reglamento (UE) 2016/679, art. 35. Fecha: 2026-12-03.

## Datos del proyecto

- **Rol en el tratamiento:** Pendiente de declaración por la titular; la constitución no tiene sección «Datos personales» y no se amplía en esta entrega.
- **Interesados:** Titular (perfil y criterios) y terceros visibles en las ofertas de LinkedIn que se listan y abren.
- **Categorías especiales:** No se tratan categorías del art. 9 RGPD en esta entrega.
- **Estado de la DPIA:** Sin evaluación formal aprobada. Esta entrega documenta el tratamiento automatizado de ofertas con minimización y nota de riesgo (DP-14; RGPD 35).

Fuente: docs/CONSTITUTION.md (sin sección «Datos personales»); `src/job_helper/application/offer_collection.py`

> **Hueco:** La constitución no declara datos personales; la titular debe fijar el rol y la base jurídica definitiva antes de tratar datos reales de candidatura.

## 1. Descripción del tratamiento y sus fines

Ayuda personal a buscar empleo: la titular copia plantillas a `profile.md` y `criteria.yaml` en local (ignorados por git), rellena perfil libre y criterios estructurados. `collect_offers`, con el puerto `OfferSource` y sus adaptadores, lista tarjetas y abre fichas de LinkedIn; la titular decide las candidaturas. No hay servidor central en el diseño v1.

Fuente: README.md; .gitignore; profile.example.md; criteria.example.yaml

## 2. Necesidad y proporcionalidad

Minimización: solo los atributos de `JobOffer` necesarios para acotar candidaturas; plantillas en el repo con datos ficticios. El contacto visible en la ficha no se guarda ni se reutiliza fuera del proceso, y los ids vistos no se persisten entre ejecuciones en esta entrega. Conservación: local bajo control de la titular; sin backup en el repositorio.

Fuente: README.md; docs/CONSTITUTION.md, sección «Principios»; `src/job_helper/application/offer_collection.py`

> **Nota DP-02 (RGPD 6):** la base jurídica orientativa es el interés legítimo de la titular en su búsqueda laboral personal. Queda pendiente de confirmación: la constitución no declara datos personales y no se amplía en esta entrega.

## 3. Riesgos para los derechos de los interesados

| Riesgo | Probabilidad | Gravedad | Ítem y artículo |
| --- | --- | --- | --- |
| Filtración de perfil real al remoto git | Media | Alta | DP-01; art. 5 RGPD; DP-11; art. 32 RGPD |
| Exposición de sesión de navegador al automatizar LinkedIn | Media | Media | DP-11; art. 32 RGPD |
| Recogida automatizada de ofertas de terceros | Media | Media | DP-14; art. 35 RGPD |
| Inferencias de un futuro modelo sobre datos de perfil | Baja (IA no integrada) | Media | DP-03; art. 22 (revisar si aplica) |

Fuente: docs/CONSTITUTION.md; docs/security.md

> **Nota DP-14 (RGPD 35):** la recogida automatizada de ofertas ya está en código; no hay perfilado, predicción ni decisiones sobre terceros. La titular acepta el riesgo en entorno personal. Si se integra IA o se incorporan proveedores externos, revisar esta evaluación antes de tratar datos con ellos.

## 4. Medidas previstas

| Riesgo | Medida | Estado |
| --- | --- | --- |
| Filtración git | `profile.md` y `criteria.yaml` en `.gitignore`; revisión antes de commit | Hecha en repo |
| Sesión navegador | Uso local de Chrome; sin credenciales en git | Parcial |
| Recogida automatizada | `OfferSource` con ids vistos, exclusiones y cupos; contacto de ficha no persistido; sin persistencia de ids entre ejecuciones | Hecha en código |
| Inferencias modelo | Humano decide ofertas; lista acotada 0–5 | Prevista en producto |
| Proveedores externos de IA o nube | Decisión pendiente; revisar DPIA y contrato de encargado antes de enviar datos | Pendiente |

Fuente: .gitignore; docs/CONSTITUTION.md; `src/job_helper/application/offer_collection.py`

## Registro local de trazas

- **Monitoreo local de trazas:**
- **Dónde se guardan:**
- **Retención documentada:**
- **Ámbito y acceso:**

Fuente: entrevista (2026-12-03)

> **Hueco:** No hay Langfuse ni otro registro local activo (`traceMonitoring` ausente en detect).

## Revisión

La titular del proyecto revisa esta evaluación al declarar datos personales en la constitución, al integrar IA o al incorporar proveedores externos de IA o nube. Esta entrega documenta la recogida automatizada de ofertas sin ampliar la constitución.

Fuente: entrevista (2026-12-03)

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
