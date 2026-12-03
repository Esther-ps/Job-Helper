<!-- setup-compliance sha256=a8b12f581cb86d6dd7710d2d36ffb2c580aa3e4e1c323c1f2eacb3a158fa224e -->
# Threat model

Fecha: 2026-12-03.

## Activos

| Activo | Dónde está | Por qué importa |
| --- | --- | --- |
| `profile.md`, `criteria.yaml` | PC local (gitignore) | Datos personales de búsqueda de empleo |
| Sesión de Chrome / Playwright | Navegador local | Acceso a LinkedIn |
| Plantillas y código | Repositorio git | Integridad del producto |
| Modelos locales (Ollama, futuro) | PC local | Inferencias sobre perfil |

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
| T-01 | Inyección de instrucciones en prompts | Modelo local | Separación en `infrastructure/ai/`; revisión humana de salidas |
| T-02 | Fuga de datos por respuestas del modelo | Perfil | No enviar perfil completo a servicios cloud no declarados; Ollama local previsto |
| T-03 | Envenenamiento de datos en criterios | criteria.yaml | Validación Pydantic prevista; plantilla versionada |
| T-04 | Commit accidental de datos reales | Perfil | `.gitignore` y revisión pre-commit |
| T-05 | Robo de sesión de navegador | Chrome | Uso solo en máquina personal; sin compartir perfil de usuario |

Fuente: docs/ARCHITECTURE.md; .gitignore; entrevista (2026-12-03)

## Riesgo residual

Automatización de LinkedIn y modelos locales sin hardening completo hasta que exista el código; la titular acepta el riesgo en entorno personal.

Fuente: entrevista (2026-12-03)

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
