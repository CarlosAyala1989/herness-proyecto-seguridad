# Configuraciones de referencia

Archivos copiados del repositorio para revisar la configuración de Hermes:

| Archivo | Uso |
| --- | --- |
| [.env.ejemplo](.env.ejemplo) | Variables del backend, MariaDB, SSH, canales, IA, monitoreo y tareas; contiene valores demostrativos. |
| [infraestructura/compose.yaml](infraestructura/compose.yaml) | MariaDB 11.8.9, volumen persistente, red y comprobación de salud. |
| [alembic.ini](alembic.ini) | Ubicación de las migraciones y sus revisiones. |
| [pyproject.toml](pyproject.toml) | Dependencias fijadas, versión del paquete, CLI y herramientas de desarrollo. |
| [infraestructura/manifiesto_slack.ejemplo.yaml](infraestructura/manifiesto_slack.ejemplo.yaml) | Plantilla de la aplicación Slack. |
| [infraestructura/estudio_32.json.ejemplo](infraestructura/estudio_32.json.ejemplo) | Ejemplo de configuración del protocolo de estudios. |
| [infraestructura/estudio_32_investigacion.json](infraestructura/estudio_32_investigacion.json) | Selección de investigación conservada del repositorio. |

Para ejecutar Hermes, usar estos archivos en sus ubicaciones originales en la
raíz del repositorio o en `../codigo/`, donde existe el árbol completo. Crear
`.env` desde `.env.ejemplo`, establecer contraseñas distintas y aplicar `chmod 600 .env`.
Las claves SSH y los tokens reales pertenecen a `.secretos/` y `.env` locales.

Los planes de estudios se incluyen como documentación de la implementación.
Su presencia no inicia ni autoriza experimentos. El protocolo de ejecución y
supervisión está en [supervision_experimentos.md](../codigo/documentacion/supervision_experimentos.md).
