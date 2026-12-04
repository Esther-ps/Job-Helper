<!-- setup-compliance sha256=a8b12f581cb86d6dd7710d2d36ffb2c580aa3e4e1c323c1f2eacb3a158fa224e -->
# Threat model

Fecha: 2026-12-03.

## Activos

| Activo | Dónde está | Por qué importa |
| --- | --- | --- |
| `profile.md`, `criteria.yaml` | PC local (gitignore) | Datos personales de búsqueda de empleo |
| Sesión de Chrome / Playwright | Navegador local | Acceso a LinkedIn |
| Ofertas listadas y abiertas | Memoria del proceso | Tarjetas y fichas de LinkedIn; el contacto visible en ficha no se persiste |
| Plantillas y código | Repositorio git | Integridad del producto |
| Proveedor de IA (futuro, pendiente de decisión) | Sin fijar | Inferencias futuras sobre perfil y ofertas |

Fuente: README.md; .gitignore; pyproject.toml

## Actores

| Actor | Acceso | Motivación |
| --- | --- | --- |
| Titular (Esther) | Admin del PC | Usar la herramienta |
| Terceros en red | Remoto | Acceso indebido si expone servicios |
| Proveedores web (LinkedIn) | Sesión del navegador | Superficie de automatización |

Fuente: docs/CONSTITUTION.md; entrevista (2026-12-03)

## Amenazas y mitigaciones

| Id | Amenaza | Activo | Mitigación |
| --- | --- | --- | --- |
| T-01 | Inyección de instrucciones en prompts | Modelo (futuro) | Separación en `infrastructure/ai/`; revisión humana de salidas |
| T-02 | Fuga de datos por respuestas del modelo | Perfil | No enviar perfil completo ni datos de contacto a servicios de IA no declarados; proveedor pendiente de decisión y minimización de campos |
| T-03 | Envenenamiento de datos en criterios | criteria.yaml | Validación Pydantic prevista; plantilla versionada |
| T-04 | Commit accidental de datos reales | Perfil | `.gitignore` y revisión pre-commit |
| T-05 | Robo de sesión de navegador | Chrome | Uso solo en máquina personal; sin compartir perfil de usuario |
| T-06 | Persistencia involuntaria de contacto de la ficha | Ofertas | El contacto visible en la ficha solo vive en memoria del proceso; no se escribe en `runs.jsonl`, en ficheros versionados ni se envía a modelos |
| T-07 | Envío de perfil u ofertas a proveedores de IA en la nube | Perfil y ofertas | Proveedor pendiente de decisión; enviar solo los campos necesarios y documentar el encargado antes de integrar |

Fuente: docs/ARCHITECTURE.md; docs/dpia.md; .gitignore; entrevista (2026-12-03)

## Riesgo residual

Automatización de LinkedIn ya en código, con freno y pausas humanas; el proveedor de IA y su despliegue están pendientes de decisión. La titular acepta el riesgo en entorno personal.

Fuente: entrevista (2026-12-03); `src/job_helper/application/offer_collection.py`

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
