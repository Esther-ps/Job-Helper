<!-- setup-compliance sha256=ee2c4fe6be6b256a08daba79153e58f96da1408b431aabe95cbdb38e23d788cc -->
# Clasificación según el AI Act

Reglamento (UE) 2024/1689, CELEX 32024R1689. Fecha: 2026-12-03.

## Sistema evaluado

- **Descripción:** job-helper es software local que ayuda a una sola persona a acotar ofertas de empleo. Esta entrega añade recogida automatizada de ofertas en LinkedIn: listar tarjetas y abrir fichas. La IA aún no está integrada; cuando se decida proveedor y despliegue, apoyará puntuación y resúmenes desde `infrastructure/ai/`, sin decisiones automatizadas sobre terceros.
- **Rol de la persona responsable:** Responsable del despliegue en su propio PC (uso no profesional como proveedor).

Fuente: docs/CONSTITUTION.md, sección «Objetivo»; README.md; entrevista (2026-12-03)

## Categoría propuesta

- **Categoría:** Riesgo mínimo
- **Motivo:** Herramienta de productividad personal sin dependencias de IA registradas en el manifiesto en esta versión; la recogida automatizada de ofertas no decide sobre personas y la titular elige las candidaturas. No encaja en prácticas prohibidas ni en los sistemas de alto riesgo del anexo III en el uso previsto.
- **Artículos y anexos:** Art. 6 (fuera de alto riesgo en el despliegue actual); art. 50 no aplica mientras no haya interacción con el público como chatbot obligatorio.

Fuente: entrevista (2026-12-03); pyproject.toml (sin stack LLM instalado aún)

## Recorrido de la clasificación

| Paso | Pregunta | Respuesta | Artículo |
| --- | --- | --- | --- |
| 1 | Prácticas prohibidas | No aplica | art. 5 |
| 2 | Producto del anexo I | No | art. 6.1, anexo I |
| 3 | Ámbito del anexo III | No en uso personal de recomendación | art. 6.2, anexo III |
| 4 | Excepciones | No evaluadas en detalle | art. 6.3 y 6.4 |
| 5 | Transparencia | Sin obligaciones art. 50 en el estado actual | art. 50 |

Fuente: entrevista (2026-12-03)

## Obligaciones asociadas

La recogida automatizada de ofertas ya está en código y no decide sobre personas. Documentar cambios cuando se integre un modelo generativo o cuando un proveedor externo trate datos; revisar esta ficha antes de publicar versiones que expongan el sistema a terceros.

Fuente: Reglamento (UE) 2024/1689, arts. 6 y 50

## Siguiente revisión

Decidir proveedor y despliegue de IA e integrar el stack previsto en `infrastructure/ai/`; decidir ranking automático o despliegue fuera del PC personal.

Fuente: docs/ARCHITECTURE.md; entrevista (2026-12-03)

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
