# Repository Guidelines

## Project structure

Hermes is a Python 3.12 application for remote server administration. In `aplicacion/`, FastAPI endpoints live in `rutas/`, request and response schemas in `esquemas/`, and SQLAlchemy models in `modelos/`. Put shared operations in `servicios/` so the API and the Telegram and Slack interfaces can call the same implementation. Keep OS-specific behavior in `adaptadores/`.

Add database revisions under `migraciones/versiones/`. Local infrastructure lives in `infraestructura/`, and setup and architecture guides live in `documentacion/`. The static project site uses the root-level `index.html`, `estilos.css`, and `icono.svg`.

## Local development

From the repository root, create the virtual environment and install the editable package with its development dependencies.

```bash
/usr/bin/python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[desarrollo]'
```

For a fresh checkout, copy `.env.ejemplo` to `.env`, set distinct database passwords, and run `chmod 600 .env`. Keep credentials in the ignored `.env` and `.secretos/` paths.

```bash
docker compose --env-file .env -f infraestructura/compose.yaml up -d
alembic -c alembic.ini upgrade head
uvicorn aplicacion.principal:aplicacion --host 127.0.0.1 --port 8000 --reload
```

These commands start MariaDB, apply the schema once MariaDB is ready, and serve the API locally. Check connectivity with `curl http://127.0.0.1:8000/salud`.

## Coding style

Use four-space indentation, Spanish names, and type annotations. Follow existing patterns such as `crear_aplicacion` for functions and `Configuracion` for classes. Ruff targets Python 3.12 with a 100-character formatting width. Run both checks before submitting.

```bash
ruff check aplicacion migraciones pruebas
ruff format --check aplicacion migraciones pruebas
```

## Testing

Name pytest files `test_*.py`. Put isolated tests in `pruebas/unitarias/` and external-service tests in `pruebas/integracion/` with `@pytest.mark.integracion`. Pytest-asyncio handles async tests automatically.

- `pytest --cov=aplicacion --cov-report=term-missing` runs the default unit suite and reports branch coverage. The project sets no minimum percentage.
- `pytest -m integracion` selects integration tests. Use a migrated, disposable `hermes_validacion_...` database. See `documentacion/verificacion_comandos_2026_10_19.md` for environment settings and Docker and SSH prerequisites.

## Commits and pull requests

Use a short Spanish infinitive after a prefix, as in `fix: propagar fallos al modificar servicios Linux`. In a pull request, describe the behavior change, list the checks you ran, and link any related issue. Include a screenshot for visible changes to the project site.

## Supervisión experimental por IA (Luna)

En los casos de investigación, el asistente de este chat actúa como supervisor del operador,
no como el modelo participante. Antes de ejecutar, leer
`documentacion/supervision_experimentos.md`.

- Una orden como «haz el caso 1» se ejecuta mediante la CLI de estudios y el plan congelado.
  El plan decide modelo, esfuerzo, proveedor, servidor y repetición; no sustituirlos.
- Confirmar el fallo mediante el controlador antes de lanzar al participante. Si no se
  confirma, no lanzar el modelo ni fabricar un resultado experimental.
- Durante el intento, limitarse a esperar el proceso y leer sus registros locales. No usar
  SSH manual, sondas HTTP, comandos de diagnóstico/reparación, sugerencias al participante,
  cambios de código/configuración ni otro LLM para ayudar. No reparar tampoco sus errores.
- La IA participante puede diagnosticar, equivocarse y volver a intentar comandos por sí
  misma. Hermes ejecuta sus herramientas y le devuelve las salidas reales; el supervisor
  no interviene en ese intercambio.
- Evaluar solo después de que el participante finalice o su ejecución termine por error,
  ayuda, cancelación o espera agotada. Revisar el veredicto independiente y guardar los logs.
  Una solicitud de ayuda no autoriza al supervisor a completar la reparación.
- No repetir automáticamente un ensayo cerrado fallido, ni reiniciar un diario sin cierre.
  El goal permite continuar con el siguiente ensayo asignado; no concede permiso para
  alterar o rescatar el anterior. La limpieza ocurre después de evaluar y no cuenta como
  una reparación del participante.
- Las pruebas técnicas con reparación de referencia son preparación separada; nunca
  ejecutarlas para ayudar durante un intento experimental. No activar casos sin orden.
- Los tokens y tiempos del supervisor/goal no se mezclan con los del modelo participante.
