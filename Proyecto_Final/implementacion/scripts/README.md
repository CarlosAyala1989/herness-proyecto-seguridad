# Scripts de instalación

Copias íntegras de los scripts existentes, con sus rutas relativas originales:

| Archivo | Función |
| --- | --- |
| [instalar.sh](instalar.sh) | Entrada de instalación; detecta una copia local o descarga la versión solicitada y delega en el instalador local. |
| [infraestructura/instalar_local.sh](infraestructura/instalar_local.sh) | Prepara dependencias, entorno Python, configuración, MariaDB, migraciones, administrador y servicios systemd. |

Estas copias facilitan la revisión del proceso. Para instalar, utilizar el
árbol completo del repositorio, donde también están `pyproject.toml`,
`.env.ejemplo` y el backend. Desde la raíz del repositorio:

```bash
bash instalar.sh --help
bash instalar.sh
```

También se incluyen ambos scripts en `../codigo/`, junto a sus dependencias.
No ejecutar los instaladores desde esta carpeta aislada: sus rutas dependen
del árbol completo y el script de entrada puede iniciar una descarga.

El instalador admite Ubuntu 24.04 y Debian 12/13 con systemd; se ejecuta como
usuario normal con sudo y terminal interactiva. La preparación de tokens,
credenciales y servicios se explica en la
[guía de instalación automática](../codigo/documentacion/instalacion_automatica.md).
