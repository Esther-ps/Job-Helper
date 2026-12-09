<!-- setup-compliance sha256=ee2c4fe6be6b256a08daba79153e58f96da1408b431aabe95cbdb38e23d788cc -->
# Clasificación según el AI Act

Reglamento (UE) 2024/1689, CELEX 32024R1689. Fecha: 2026-12-09.

## Sistema evaluado

- **Descripción:** job-helper es software local que ayuda a una sola persona a acotar ofertas de empleo. Recoge ofertas en LinkedIn o en ficheros de prueba y las puntúa con reglas locales (`score_offer` en dominio). Groq (`GroqFitExplainer`) genera texto de apoyo opcional; `GroqCoverLetterGenerator` y `GroqAdaptedCvGenerator` redactan cartas y currículums adaptados bajo demanda en el notebook para ofertas ya seleccionadas. Ningún modelo altera la puntuación. La titular decide las candidaturas y el envío de documentos. El sistema no decide sobre terceros.
- **Rol de la persona responsable:** Responsable del despliegue en su propio PC (uso no profesional como proveedor).

Fuente: docs/CONSTITUTION.md, sección «Objetivo»; README.md

## Categoría propuesta

- **Categoría:** Riesgo mínimo
- **Motivo:** Herramienta de productividad personal. Las reglas locales puntúan el encaje; Groq redacta texto de apoyo, cartas y currículums adaptados solo si la titular lo pide; la titular elige las candidaturas y el sistema no decide sobre terceros. No encaja en prácticas prohibidas ni en los sistemas de alto riesgo del anexo III en el uso previsto.
- **Artículos y anexos:** Art. 6 (fuera de alto riesgo en el despliegue actual); art. 50 no aplica mientras no haya interacción con el público como chatbot obligatorio.

Fuente: pyproject.toml (`groq`, `mem0ai`); `src/job_helper/infrastructure/ai/groq_fit_model.py`; `src/job_helper/infrastructure/ai/groq_cover_letter.py`; `src/job_helper/infrastructure/ai/groq_adapted_cv.py`; docs/CONSTITUTION.md

## Recorrido de la clasificación

| Paso | Pregunta | Respuesta | Artículo |
| --- | --- | --- | --- |
| 1 | Prácticas prohibidas | No aplica | art. 5 |
| 2 | Producto del anexo I | No | art. 6.1, anexo I |
| 3 | Ámbito del anexo III | No en uso personal de recomendación | art. 6.2, anexo III |
| 4 | Excepciones | No evaluadas en detalle | art. 6.3 y 6.4 |
| 5 | Transparencia | Sin obligaciones art. 50 en el estado actual | art. 50 |

Fuente: Reglamento (UE) 2024/1689; docs/CONSTITUTION.md

## Obligaciones asociadas

Las reglas locales puntúan ofertas; Groq genera texto de apoyo, cartas y currículums adaptados; la titular decide candidaturas y no hay decisión automatizada sobre terceros. Revisar esta ficha si el ranking diario 0–5 queda automatizado o si el sistema se expone a terceros.

Fuente: Reglamento (UE) 2024/1689, arts. 6 y 50

## Siguiente revisión

Revisar esta ficha si el sistema se despliega fuera del PC personal, se expone a terceros como servicio o se automatizan candidaturas sin revisión humana. La orquestación diaria 0–5 está implementada; la decisión de aplicar sigue en la titular.

Fuente: docs/ARCHITECTURE.md; docs/CONSTITUTION.md

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
