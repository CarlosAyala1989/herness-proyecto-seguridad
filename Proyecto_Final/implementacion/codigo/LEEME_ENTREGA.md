# Código fuente incluido

Esta carpeta conserva los archivos versionados del backend Hermes 0.14.1 y sus
recursos de instalación. No contiene el entorno virtual ni la configuración privada.

| Ruta | Responsabilidad |
| --- | --- |
| [aplicacion/principal.py](aplicacion/principal.py) | Construcción y ciclo de vida de la aplicación FastAPI. |
| [aplicacion/rutas/](aplicacion/rutas/) | API HTTP de salud y operaciones administrativas. |
| [aplicacion/esquemas/](aplicacion/esquemas/) | Contratos y validación de solicitudes y respuestas. |
| [aplicacion/modelos/](aplicacion/modelos/) | Persistencia con SQLAlchemy. |
| [aplicacion/servicios/](aplicacion/servicios/) | Operaciones compartidas, autorización y auditoría. |
| [aplicacion/adaptadores/](aplicacion/adaptadores/) | Comandos y recopiladores específicos de Linux y Windows. |
| [aplicacion/interfaces/](aplicacion/interfaces/) | Integraciones con Telegram y Slack. |
| [aplicacion/comandos/](aplicacion/comandos/) | CLI, configuración, registro de servidores y estudios. |
| [migraciones/](migraciones/) | Evolución del esquema de MariaDB mediante Alembic. |
| [pruebas/](pruebas/) | Suite unitaria y pruebas de integración. |
| [infraestructura/](infraestructura/) | MariaDB con Compose, instalador local y planes de estudios. |
| [documentacion/](documentacion/) | Guías técnicas y de validación del repositorio original. |
| [pyproject.toml](pyproject.toml) | Versión, dependencias y configuración de herramientas. |

## Preparación manual de esta copia

Ejecutar desde `Proyecto_Final/implementacion/codigo/`:

```bash
/usr/bin/python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[desarrollo]'
cp .env.ejemplo .env
chmod 600 .env
```

Cambiar las dos contraseñas demostrativas en `.env` antes de iniciar MariaDB.
Continuar con [instalación local](documentacion/instalacion_local.md) para levantar
la base, aplicar migraciones, crear el administrador e iniciar la API.

La configuración Compose conserva los nombres y puertos del proyecto original;
elegir una sola copia de Hermes para la instalación en un mismo equipo.

Para comprobar la suite unitaria y el estilo desde esta carpeta:

```bash
.venv/bin/ruff check aplicacion migraciones pruebas
.venv/bin/ruff format --check aplicacion migraciones pruebas
.venv/bin/pytest --cov=aplicacion --cov-report=term-missing
```

El [README original](README.md) se conserva sin modificaciones como parte de la
instantánea. Sus enlaces al sitio estático corresponden a la raíz del repositorio
original; el sitio web no forma parte de esta copia del backend.
