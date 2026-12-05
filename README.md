# job helper

Copyright (C) 2026 Esther Patiño

Licencia [GNU General Public License v3.0](LICENSE).

Ayuda personal para buscar empleo en tu PC con Windows. El dominio modela criterios, exclusiones y presupuesto de volumen; la sesión de Chrome por CDP, el ritmo humano de pausas y el freno de ejecución (`RunBrake`) están en el código. `build_app` (`job_helper.composition`) cablea adaptadores y expone `run_daily_selection`: recoge ofertas, las puntúa y devuelve entre cero y cinco que superan el umbral. Groq y Mem0 son opcionales; SQLite es obligatorio para el estado operativo. El notebook Jupyter llega en pasos posteriores.

## Requisitos

- [uv](https://docs.astral.sh/uv/)
- Python **3.13** (ver `.python-version`)
- Google Chrome (sesión por CDP con Playwright; necesario para la recogida en LinkedIn)

## Instalación

```powershell
uv sync
```

## Perfil y criterios

En el repositorio solo hay plantillas con datos ficticios:

- `profile.md` — texto libre del perfil (reglas de puntuación y, si hay Groq, explicación).
- `criteria.yaml` — criterios estructurados para el script (validación vía `load_criteria`). `fit_threshold` va de 0 a 100.

Desde la raíz del proyecto, en PowerShell:

```powershell
Copy-Item profile.example.md profile.md
Copy-Item criteria.example.yaml criteria.yaml
```

`.gitignore` deja fuera `profile.md` y `criteria.yaml`. No subas tus datos reales al repositorio.

Validación de criterios:

```powershell
uv run python -c "from pathlib import Path; from job_helper.infrastructure.storage.criteria import load_criteria; load_criteria(Path('criteria.example.yaml'))"
```

## Chrome y sesión de LinkedIn

`ChromeSession` (`job_helper.infrastructure.browser.chrome_session`) controla un Chrome con perfil dedicado en `.job-helper/chrome-profile` (ignorado por git). No usa tu perfil personal de Chrome.

1. **Primer acceso:** `first_login()` abre Chrome visible con ese perfil; inicias sesión en LinkedIn a mano y cierras el navegador.
2. **Automatización posterior:** `start()` arranca Chrome con puerto de depuración en `127.0.0.1`, escribe el puerto en `data/chrome-port` y `connect()` enlaza por CDP con Playwright. Comprueba cookie `li_at` (valor no vacío y sin caducar), ausencia de modo automatización (`navigator.webdriver`) y cierra la sesión si algo falla.
3. **Cierre:** `close()` termina Chrome, cierra Playwright y borra el fichero del puerto.

No se lanzan flags de evasión ni headless; si aparece CAPTCHA, restricción o cierre de sesión, `RunBrake` detiene la ejecución, crea `data/run-block` y deja una línea en `data/runs.jsonl`. Para reanudar, borra `data/run-block` a mano.

Las pausas se calculan en dominio (`human_pacer`); el `time.sleep` real está en `infrastructure/browser/sleep.py`.

## Flujo diario (selección de ofertas)

`build_app()` (`job_helper.composition`) expone `run_daily_selection`: carga `profile.md` y `criteria.yaml`, comprueba `data/run-block` (también **antes** de arrancar Chrome en modo LinkedIn), recoge ofertas, las puntúa y devuelve entre cero y cinco que superan `fit_threshold`, ordenadas por puntuación. Cada ejecución deja una línea en `data/runs.jsonl` con `completed`, `completed_empty`, `completed_partial` (cupo agotado con progreso) o `failed` (error, incluido SQLite o registro). Groq y Mem0 son opcionales; si fallan, la selección sigue con SQLite.

Por defecto la fuente es LinkedIn (`offer_source_mode=linkedin`). Adaptadores: `linkedin_offer_source` (Playwright tras `ChromeSession.connect`) y `file_offer_source` (JSON local, sin red).

### Probar sin red ni datos personales

Usa solo fixtures del repositorio y un directorio `data/` temporal; no llames a Groq, Mem0 ni LinkedIn:

```powershell
uv run python -c "from job_helper.composition import OfferSourceMode, build_app; from pathlib import Path; app = build_app(offer_source_mode=OfferSourceMode.FILE, fixtures_root=Path('tests/fixtures/linkedin'), criteria_path=Path('tests/fixtures/criteria-backend-madrid.yaml'), profile_path=Path('profile.example.md'), data_dir=Path('data/tmp-daily-test')); result = app.run_daily_selection(); print(app.format_selection(result))"
```

Comprueba: como mucho cinco ofertas; todas por encima del umbral; orden descendente; mensaje si no hay candidatas. `collect_offers` y `score_offers` siguen en `application/` para el detalle de exclusiones, cupos y puntuación.

## Puntuación de ofertas

`score_offer` (`job_helper.domain.offer_scoring`) calcula un entero 0–100: media ponderada de las seis dimensiones de `Criteria.rubric` (`stack_fit`, `seniority`, `modality_and_location`, `salary`, `company_trust`, `company_size`). Devuelve también la puntuación de cada dimensión. El encaje de stack usa solo la sección `## Stack` del perfil (`### Dominado` y `### En aprendizaje`): media ponderada por tecnología (peso 100 dominado, 50 en aprendizaje), sin bonificaciones que superen 100. Misma oferta, mismo perfil y mismos criterios producen la misma cifra. `score_offers` (`job_helper.application.offer_scoring`) aplica esa función a cada `JobOffer` pendiente, con `Criteria` y el texto de `profile.md` (`load_profile`). Groq (`GroqFitExplainer` en `infrastructure/ai/`) es opcional: recibe perfil, criterios, campos de `JobOffer` (incluye la descripción) y la puntuación ya calculada, y redacta explicación breve, fortalezas y requisitos no cubiertos. No calcula ni altera la cifra; si el JSON trae `score`, se descarta. Las explicaciones se validan antes de guardarse; si fallan la validación o la llamada, la valoración sigue con textos vacíos. Sin `GROQ_API_KEY`, sin modelo o si la llamada falla, la valoración sigue igual. `JobOffer` no tiene campo de contacto. Las ofertas con puntuación estrictamente menor que `limits.fit_threshold` no salen; el resto se ordena de mayor a menor puntuación.

Variables en `.env` (gitignore). No subas `.env` al repositorio. Crea el fichero solo si aún no existe; si ya tienes claves locales, añade las variables nuevas sin sobrescribirlo:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
# Si .env ya existe, abre .env y .env.example y copia solo las líneas que falten
# (p. ej. QDRANT_URL=http://localhost:6333).
uv run --env-file .env python -c "print('entorno cargado')"
```

Ejemplo con explicación Groq y Qdrant local (tras `docker compose up -d qdrant`): las variables mínimas son `GROQ_API_KEY`, `GROQ_MODEL` y `QDRANT_URL=http://localhost:6333`.

SQLite (`SqliteOfferScoreStore` en `infrastructure/storage/`) es el estado operativo: en `data/offer-scores.sqlite` guarda `linkedin_id`, visto o descartado, puntuación total, puntuación por dimensión y motivos. Mem0 (`Mem0OfferMemory` en `infrastructure/ai/`) es memoria semántica auxiliar de los mismos hechos, con FastEmbed local (`BAAI/bge-small-en-v1.5`, sin clave), historial `data/mem0-history.db`, caché FastEmbed en `data/fastembed-cache`, respaldo Hugging Face en `data/huggingface` y vectores en Qdrant (servidor Docker, no embebido). La telemetría de Mem0 va desactivada antes de cargar el SDK (`MEM0_TELEMETRY=False`). Si hay clave Groq, Mem0 puede declarar un LLM Groq; `remember` usa `infer=False`. Un fallo al recordar no aborta la valoración. No se persisten la descripción completa ni datos de contacto. `score_offers` omite ids de `score_store.seen_ids()` y no repite el mismo `linkedin_id` dentro de una ejecución. El llamador reutiliza `seen_ids=score_store.seen_ids()` en `collect_offers`.

### Qdrant (Mem0)

Mem0 necesita Qdrant en marcha. Asegúrate de que `.env` define `QDRANT_URL=http://localhost:6333` (o la URL de tu instancia), sin machacar un `.env` que ya tengas.

```powershell
docker compose up -d qdrant
docker compose ps qdrant
curl http://localhost:6333/healthz
```

Para parar el contenedor sin borrar datos: `docker compose stop qdrant`. Los datos persisten en `data/qdrant-storage/` (dentro de `data/`, gitignore).

La suite por defecto no llama a Groq, no exige Docker y no abre Qdrant: sustituye los puertos `FitExplainer` y `OfferMemory` y usa SQLite temporal o en memoria.

## Tests y lint

```powershell
uv run pytest
uv run ruff check
uv run ruff format --check
uv run lint-imports
```

Mapa de capas y reglas: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).