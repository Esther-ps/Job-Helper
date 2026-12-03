<!-- setup-compliance sha256=f4fa594df9d831d627bfeb7320a9b3220a44caf2d4e973fe5d787fe2175d152a -->
# Evaluación de impacto en la protección de datos (DPIA)

Reglamento (UE) 2016/679, art. 35. Fecha: 2026-12-03.

## Datos del proyecto

- **Rol en el tratamiento:**
- **Interesados:**
- **Categorías especiales:**
- **Estado de la DPIA:**

Fuente: docs/CONSTITUTION.md (sin sección «Datos personales»)

> **Hueco:** La constitución no declara datos personales; el rol y el estado de la DPIA hay que fijarlos antes de tratar datos reales de candidatura.

## 1. Descripción del tratamiento y sus fines

Ayuda personal a buscar empleo: la titular copia plantillas a `profile.md` y `criteria.yaml` en local (ignorados por git), rellena perfil libre y criterios estructurados, y usará más adelante Playwright y modelos locales para listar ofertas. No hay servidor central en el diseño v1.

Fuente: README.md; .gitignore; profile.example.md; criteria.example.yaml

## 2. Necesidad y proporcionalidad

Minimización: solo datos que la titular introduce; plantillas en el repo con datos ficticios. Conservación: local bajo control de la titular; sin backup en el repositorio.

Fuente: README.md; docs/CONSTITUTION.md, sección «Principios»

> **Hueco:** Base jurídica y plazos de conservación explícitos cuando exista tratamiento automatizado de ofertas vinculado a LinkedIn.

## 3. Riesgos para los derechos de los interesados

| Riesgo | Probabilidad | Gravedad | Ítem y artículo |
| --- | --- | --- | --- |
| Filtración de perfil real al remoto git | Media | Alta | DP-01; art. 32 RGPD |
| Exposición de sesión de navegador al automatizar LinkedIn | Media | Media | DP-02; art. 32 RGPD |
| Inferencias del modelo sobre datos de perfil | Baja | Media | DP-03; art. 22 (revisar si aplica) |

Fuente: docs/CONSTITUTION.md; docs/security.md

> **Hueco:** Inventario formal DP-NN pendiente de activar data-protection-guideline en constitución.

## 4. Medidas previstas

| Riesgo | Medida | Estado |
| --- | --- | --- |
| Filtración git | `profile.md` y `criteria.yaml` en `.gitignore`; revisión antes de commit | Hecha en repo |
| Sesión navegador | Uso local de Chrome; sin credenciales en git | Parcial |
| Inferencias modelo | Humano decide ofertas; lista acotada 0–5 | Prevista en producto |

Fuente: .gitignore; docs/CONSTITUTION.md

## Registro local de trazas

- **Monitoreo local de trazas:**
- **Dónde se guardan:**
- **Retención documentada:**
- **Ámbito y acceso:**

Fuente: entrevista (2026-12-03)

> **Hueco:** No hay Langfuse ni otro registro local activo (`traceMonitoring` ausente en detect).

## Revisión

La titular del proyecto revisa esta evaluación al añadir `## Datos personales` en la constitución o al integrar scraping de ofertas.

Fuente: entrevista (2026-12-03)

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
