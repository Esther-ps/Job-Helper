# job helper

Copyright (C) 2026 Esther Patiño

Licencia [GNU General Public License v3.0](LICENSE).

Ayuda personal para buscar empleo en tu PC con Windows. El dominio modela criterios, exclusiones y presupuesto de volumen; la sesión de Chrome por CDP, el ritmo humano de pausas y el freno de ejecución (`RunBrake`) están en el código. La recogida de ofertas v1 ya lista tarjetas y abre fichas mediante el puerto `OfferSource`. El proveedor de IA está pendiente de decisión y el notebook Jupyter llega en pasos posteriores.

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

- `profile.md` — texto libre para el modelo.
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

## Recogida de ofertas

`OfferSource` (`job_helper.application.offer_source`) define dos operaciones: listar tarjetas de una búsqueda y abrir la ficha de una tarjeta. `collect_offers` (`job_helper.application.offer_collection`) aplica ids ya vistos, exclusiones en tarjeta y en ficha, deduplicación y los cupos de `VolumeBudget` antes de devolver las ofertas. El cupo se comprueba antes de navegar (`ensure_search_available` y `ensure_offer_available`) y se consume solo tras el éxito; una ficha cuyo id no coincide con el de la tarjeta se rechaza sin consumir el cupo de apertura. Si el cupo se agota tras haber avanzado en la misma ejecución, se lanza `OfferCollectionQuotaExceeded` con las ofertas acumuladas y el presupuesto actualizado. Los adaptadores están en `infrastructure/browser/linkedin_offer_source.py` (LinkedIn con Playwright tras `ChromeSession.connect`) y en `infrastructure/storage/file_offer_source.py` (importación desde ficheros JSON sin red). Los datos de contacto visibles en la ficha no se guardan.

## Proveedor de IA (pendiente de decisión)

El proveedor de IA y su despliegue no están decididos en esta entrega. LangChain y LangGraph están previstos solo en `src/job_helper/infrastructure/ai/`; no hay modelo ni servicio fijado. Mem0 (memoria), Qdrant (búsqueda vectorial) y SQLite (persistencia local) también están previstos, **no implementados**.

## Tests y lint

```powershell
uv run pytest
uv run ruff check
uv run ruff format --check
uv run lint-imports
```

Mapa de capas y reglas: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).