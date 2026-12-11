# Uso diario

Guía de uso de Job-Helper en **Windows / PowerShell** después del [arranque](../README.md#arranque) (dependencias, perfil, criterios y Jupyter).

## Interfaz Jupyter

Desde la raíz:

```powershell
uv run jupyter notebook
```

Abre `notebooks/daily_shortlist.ipynb` y ejecuta las celdas en orden.

| Paso en el notebook | Qué hace |
| --- | --- |
| Comprobación del entorno | Valida `profile.md`, `criteria.yaml`, SQLite, bloqueos y estado de Groq/Mem0. |
| Modo **Prueba** | Ofertas ficticias en JSON, carpeta `data/notebook-prueba`, sin red ni Mem0. Con la casilla **Groq** desactivada (por defecto) no hay llamadas a APIs externas: funciona **sin conexión**. **Groq** opcional: si la activas y cargas `.env`, usa solo `profile.example.md` y fixtures de prueba. |
| Modo **Habitual** | Usa el mismo `data/` que la terminal (SQLite, `runs.jsonl`, bloqueos). Exige Chrome instalado antes de ejecutar. |
| Reiniciar datos de prueba | Botón en el notebook: borra solo `data/notebook-prueba` sin tocar tus datos reales. |
| Sesión LinkedIn | Botón **Iniciar o revisar sesión en LinkedIn**: abre Chrome con el perfil dedicado; inicio manual, sin automatizar el portal. Con `run-block` activo puedes revisar la sesión, pero la búsqueda automática sigue bloqueada. |
| Chrome desde Jupyter | La selección habitual y Playwright se ejecutan en un hilo dedicado para no chocar con el kernel de Jupyter. |
| Documentos de candidatura | Tras la selección, si Groq está configurado: **Generar paquete (carta + CV)** para ofertas ≥ umbral. Cada oferta queda en `data/offers/{id}/` (o `data/notebook-prueba/offers/` en prueba). Un fallo en una oferta no detiene el resto. Debajo, el workspace de carta por oferta: genera, edita, copia y exporta (solo **español** o **inglés**). **Regenerar** deja tu borrador intacto hasta que pulses **Usar nueva versión en el borrador**. Sobrescribir pide confirmación si ya hay ficheros. En **Jupyter dentro de Docker** la copia automática al portapapeles no está disponible: selecciona el borrador y usa **Ctrl+C**. |

El notebook versionado no incluye salidas guardadas; antes de commitear, no guardes celdas con ofertas reales visibles (usa **Cell → All Output → Clear** si hace falta).

Con Groq o Mem0 en modo habitual:

```powershell
uv run --env-file .env jupyter notebook
```

## Terminal: datos ficticios (modo FILE)

El modo `FILE` **no llama a Groq ni a Mem0** (memoria nula y sin explainer). No hace falta `.env` ni Docker. Usa plantillas y fixtures del repositorio; crea un `data/` aislado:

```powershell
uv run python -c @"
from pathlib import Path
from job_helper.composition import OfferSourceMode, build_app

app = build_app(
    offer_source_mode=OfferSourceMode.FILE,
    fixtures_root=Path('tests/fixtures/linkedin'),
    criteria_path=Path('tests/fixtures/criteria-backend-madrid.yaml'),
    profile_path=Path('profile.example.md'),
    data_dir=Path('data/tmp-daily-test'),
)
result = app.run_daily_selection()
print(app.format_selection(result))
"@
```

Comprueba: como mucho **cinco** ofertas; todas ≥ `fit_threshold`; orden descendente; mensaje claro si no hay candidatas.

## Terminal: LinkedIn (perfil real)

> **Aviso** — Job-Helper **no está afiliado ni avalado por LinkedIn**. La automatización usa tu sesión personal y puede entrar en conflicto con los términos del portal; la responsabilidad del uso recae en la titular.

1. Copia `profile.example.md` → `profile.md` y edítalo con tu información.
2. Ajusta `criteria.yaml` a tus búsquedas.
3. **Primer acceso a LinkedIn:** inicia sesión a mano con el perfil dedicado de Chrome (ver [ARCHITECTURE.md](ARCHITECTURE.md), sesión de navegador).
4. Ejecuta el flujo con el modo por defecto (`linkedin`). Si usas Groq o Mem0, carga `.env` con `--env-file`:

```powershell
uv run --env-file .env python -c @"
from job_helper.composition import build_app
app = build_app()
result = app.run_daily_selection()
print(app.format_selection(result))
"@
```

Si aparece CAPTCHA, restricción o cierre de sesión, la ejecución se frena y crea `data/run-block`. Borra ese fichero **a mano** solo cuando hayas revisado la situación.

## Mem0 y Qdrant (opcional)

Ver comandos en [COMMANDS.md](COMMANDS.md). Si Mem0 no puede arrancar, la aplicación usa memoria nula y sigue con SQLite. Datos en `data/qdrant-storage/` (gitignore).

## Privacidad, seguridad y límites de las fuentes

- **Local:** perfil, criterios, SQLite (`data/offer-scores.sqlite`), recuperación (`daily-selection-recovery.json` o fila en SQLite), logs y sesión de Chrome permanecen en tu máquina (`data/` en gitignore). SQLite guarda puntuaciones, explicaciones y, en `offer_snapshot`, un JSON completo de la oferta (incluye descripción) para re-puntuar sin volver a abrir la ficha. No persiste el contacto visible en la ficha de LinkedIn. Mem0 (opcional) almacena texto resumido de encaje y explicación, no la descripción íntegra de la oferta.
- **Groq (único destino externo de IA):** solo si configuras clave y modelo y activas el flujo correspondiente.
  - **Explicación de encaje** (`GroqFitExplainer`): envía perfil (`redact_contact_text`), preferencias y rúbrica de `criteria.yaml`, puntuación y dimensiones ya calculadas, y campos seleccionados de la oferta (incluye descripción, con el mismo saneamiento de contacto en textos). No envía URL ni `linkedin_id`.
  - **Carta de presentación** (`GroqCoverLetterGenerator`): envía perfil y preferencias con saneamiento más estricto (`sanitize_text_for_cover_letter_prompt`), campos de la oferta (sin salario anual en el payload), plantilla de referencia acotada, idioma de salida, hechos del currículum modelo (cuerpo sin bloque de contacto) y, si existen, `fit_hints` derivados de la explicación. Antes de la llamada se comprueba el payload con `assert_prompt_payload_has_no_forbidden_pii`; la respuesta se filtra con `cover_letter_output_has_forbidden_pii`. Son reglas por patrones: **no garantizan** anonimización total ni evitan que quede información identificable en texto libre del perfil; Groq actúa como encargado del tratamiento en su infraestructura.
  - **Currículum adaptado** (`GroqAdaptedCvGenerator`): envía el cuerpo del CV modelo saneado (sin nombre, contacto ni fotografía; `cv_section_outline` solo con encabezados de sección), perfil saneado, oferta (sin salario), idioma y `fit_hints` opcionales. Tras la respuesta, `adapted_cv_grounding` y `generated_document_checks` contrastan el JSON y el Markdown con el modelo; el contacto y la foto se fusionan solo en local. Si el PDF falla tras un CV nuevo, se elimina un `cv.pdf` anterior para no mezclar versiones. Los fallos de Groq (red, cuota, clave) muestran mensajes seguros sin secretos.
- **Documentos en disco:** el lote escribe bajo `data/offers/{id}/` (o `data/notebook-prueba/offers/` en prueba) `cover-letter.md`, `cv.md` y `cv.pdf` si el PDF se genera. El workspace de carta guarda el borrador en la sesión hasta que exportas a `cover-letter.md` en esa misma carpeta. Cartas antiguas en `data/cover-letters/{id}.md` se copian a la carpeta de la oferta si el destino aún no existe.
- **LinkedIn:** automatización con tu sesión; **no** implica autorización del portal. El parser HTML **no está verificado** contra el sitio en producción (solo fixtures de prueba).
- **Decisión humana:** la herramienta no envía candidaturas ni decide por terceros.

Más detalle: [security.md](security.md), [dpia.md](dpia.md), [ai-act.md](ai-act.md).

## Resolución de problemas

| Síntoma | Qué comprobar |
| --- | --- |
| `RunBlockedError` / ejecución bloqueada | Existe `data/run-block` tras un riesgo detectado; revisa LinkedIn y borra el fichero si procede. |
| No hay sesión de LinkedIn | Cookie `li_at` válida; usar flujo de primer login con Chrome dedicado (`.job-helper/chrome-profile`). |
| Chrome no arranca o CDP no responde | Puerto en `data/chrome-port`; cierra procesos Chrome colgados; revisa permisos en Windows. |
| Sin explicaciones Groq | `GROQ_API_KEY` y `GROQ_MODEL` en `.env`; sin ellas la puntuación y la selección siguen. |
| CV: falta el modelo | En habitual copia `cv.example.md` a `cv.md`; en prueba el notebook lee `cv.example.md`. Sin Groq no se llama al proveedor. |
| Mem0 / Qdrant fallan | `docker compose ps qdrant` y `QDRANT_URL`; la selección sigue sin Mem0. |
| Error SQLite / `failed` en `runs.jsonl` | Permisos de escritura en `data/`; espacio en disco. |
| Ofertas ya vistas | Comportamiento esperado: `seen_ids` en SQLite evita repetir ids procesados. |
| El notebook no arranca | `uv sync`; ejecutar desde la raíz del proyecto para que Python encuentre `job_helper`. |
| Modo prueba sin ofertas | Revisa el umbral en `tests/fixtures/criteria-backend-madrid.yaml`. |
| «Sin evaluar» en tarjetas | Groq inactivo o sin respuesta válida; la puntuación local no cambia. |