# De un CV (PDF) a `profile.md` y `criteria.yaml`

Job-Helper **no incluye aún** un importador automático desde PDF. Este documento fija convenciones para que cualquier generador futuro (script, asistente o notebook) produzca ficheros compatibles con el parser actual.

## Secciones obligatorias en `profile.md`

Usa encabezados `##` exactos (el cargador espera texto libre, pero la puntuación lee secciones concretas):

| Sección | Uso |
| --- | --- |
| `## Resumen` | Narrativa corta; no sustituye al stack. |
| `## Experiencia` | Empleos y proyectos (texto libre). |
| `## Stack` | Competencias atómicas para encaje técnico. |
| `## Idiomas` | Niveles; enlaza con `accepted_languages` en criterios. |
| `## Qué busco` / `## Qué no quiero` | Preferencias en lenguaje natural (seniority, modalidad, exclusiones suaves). |
| `## Ejemplos de ofertas ideales` / `## Ejemplos de ofertas que descartaría` | Anclas para explicaciones Groq. |

## Formato de `## Stack`

1. **Una competencia o tecnología por línea**, preferiblemente con viñeta `-`.
2. **`### Dominado`**: experiencia contrastada (p. ej. área sanitaria senior).
3. **`### En aprendizaje`**: stack en formación (p. ej. desarrollo o IA junior).
4. **No agrupar** varias tecnologías en una frase larga separada por comas; el parser las parte y pierde precisión.
5. **No dejar encabezados de categoría** (`Backend`, `Frontend`, …) como líneas sueltas **sin viñeta** mezclados con viñetas: si el bloque tiene viñetas, solo se leen las viñetas; si no hay viñetas, cada línea se trata como competencia.
6. Frases de más de 64 caracteres en «En aprendizaje» se recortan para scoring; mantén nombres cortos (`REST API`, `Tailwind CSS`).

El módulo `job_helper.domain.profile_stack.parse_tech_stack_for_scoring` usa **solo** `### En aprendizaje` para la dimensión de encaje técnico.

## Coherencia con `criteria.yaml`

Tras generar el perfil, revisa manualmente o con reglas:

| Perfil | Criterios |
| --- | --- |
| Junior en desarrollo, senior en otro ámbito | `exclusions.seniority` debe listar niveles que no aceptas en **dev** (`senior`, `lead`, …). |
| Idiomas en `## Idiomas` | `accepted_languages` en la raíz del YAML. |
| «Qué busco» (remoto, Zaragoza, HealthTech, IA, …) | Bloques `searches[].roles` y `preferences.locations` / `primary_modality`. |
| Prácticas solo remuneradas | `description_words` con «sin remunerar»; evitar `title_words: ["prácticas"]` si aceptas prácticas pagadas. |
| Tecnologías que no quieres | `exclusions.technologies` (p. ej. `cobol`). |

No modificar `rubric`, `limits.fit_threshold` ni cupos (`max_offers_opened`, …) al importar un CV: son decisión de la persona usuaria.

## Puntuaciones ya guardadas en SQLite

- Cambiar **`profile.md`** no invalida filas en `data/offer-scores.sqlite`: los ids ya puntuados con la misma `scoring_fingerprint` no se vuelven a calcular hasta que lleguen ofertas nuevas o cambie la huella de criterios.
- La huella de puntuación (`scoring_criteria_fingerprint`) depende de rúbrica, reglas, preferencias salariales, ubicaciones, modalidad y tamaños de empresa — **no** del texto del perfil.
- La huella de exclusiones cambia si editas `exclusions` o salario mínimo.

Tras un import masivo desde CV, conviene anotar si hace falta borrar SQLite o esperar ofertas nuevas para ver el encaje con el perfil regenerado.