# Validación de IA y SSH — 2 de diciembre de 2026

Se validó el inventario existente, usando SSH real a **VPS-M** y **VPS-G** con las
claves y huellas de host guardadas en Hermes. No se necesitaron contraseñas nuevas
ni un cliente HTTP configurado para ejecutar estas tareas desde `/ia`.

Resultado: **32 comprobaciones reales aprobadas**, además de **386 pruebas
unitarias aprobadas**. Ruff y su comprobación de formato pasan en todo el proyecto.
La revisión de base de datos activa es `0013`.

## Modelos reales

| CLI | Modelo | Esfuerzo | Resultado independiente |
| --- | --- | --- | --- |
| Codex | `gpt-6.2-sol` | `low` | Capacidad y archivos verificados en los dos VPS. |
| Antigravity | `gemini-4-hydrogen` | `low` | Capacidad y archivos verificados en los dos VPS. |
| Kiro | `claude-haiku-5.5` | `low` | Capacidad y archivos verificados en los dos VPS. |

Cada modelo resolvió los nombres del inventario, consultó capacidad y creó un
archivo de prueba en un directorio temporal de cada VPS. Después de la respuesta
se contrastaron CPU y RAM con otra lectura SSH y se verificaron contenido y modo
`600` de cada archivo. El verificador eliminó los directorios asignados y comprobó
su ausencia; no se aceptó la afirmación del modelo como única prueba.

Los modelos tuvieron una sesión efímera de herramientas, el prompt común y un
espacio local temporal. Se probaron las instrucciones nativas de cada CLI, no
solo una llamada aislada a su catálogo de modelos.

También se recorrió el controlador real de `InterfazIATelegram` con un objeto de
mensaje local (sin enviar mensajes al usuario): la selección previa era VPS-M,
pero la instrucción nombró VPS-G. Codex consultó por SSH únicamente VPS-G; se
comprobó el ID de destino en la auditoría y devolvió su usuario y nombre de equipo.
Esta prueba utilizó el espacio final específico del proveedor, sin un archivo
HTTP de cliente ni instrucciones duplicadas en `AGENTS.md` para Codex.

## Operaciones reales del backend

En cada VPS se comprobó:

- CPU, RAM, swap, volúmenes y discos; diagnóstico de uso y actividad.
- Listado de procesos, puertos en escucha, servicios fallidos y eventos recientes.
- Creación de archivos, copia, renombrado, permisos y comparación de contenido.
- Creación de una cuenta temporal deshabilitada, grupo temporal, pertenencia,
  bloqueo y eliminación de la cuenta.
- Creación de un servicio systemd temporal, inicio, reinicio, consulta, detención
  y retirada de su unidad.
- Conservación de un fallo de script con código de salida `7`, sin convertirlo en éxito.
- Ausencia final de los recursos temporales del ensayo.

Los recursos tenían nombres únicos `hermes-validacion-...`, `hv...` y `hg...`.
La sesión de backend realizó **38 operaciones SSH sobre dos conexiones**.
Las sesiones de los modelos también reutilizaron dos conexiones cada una:

| Sesión | Llamadas de herramientas | Operaciones SSH | Conexiones SSH |
| --- | ---: | ---: | ---: |
| Backend | 39 | 38 | 2 |
| Codex + verificador | 11 | 10 | 2 |
| Antigravity + verificador | 8 | 8 | 2 |
| Kiro + verificador | 9 | 8 | 2 |

Las métricas de cada modelo incluyen las lecturas independientes del verificador.
Las limpiezas finales de los modelos se ejecutaron en sesiones adicionales.

## Controles automatizados

Las pruebas unitarias cubren capacidad privada incorrecta, sesión caducada,
revocación de autorización antes de SSH, límite de herramientas, reutilización y
cierre de conexiones, validación de parámetros y preservación de códigos de salida.
Los permisos y la confirmación siguen comprobándose antes de abrir una operación
remota. Los scripts avanzados se auditan por SHA-256 y código de salida, sin guardar
su contenido ni su salida en MariaDB.

La prueba de terminación de procesos de la suite usa un proceso propio de prueba;
la aceptación de los VPS no necesitó detener procesos de producción.

## Repetición y alcance

Desde el repositorio, con el usuario que ejecuta Hermes y acceso a los VPS:

```bash
.venv/bin/python -m pruebas.integracion.validar_ia_ssh --ejecutar \
  --informe /ruta/privada/resultado.json
```

El ensayo crea recursos temporales y utiliza cuota real de los tres CLI. Se puede
seleccionar un subconjunto con `--proveedores codex`, o probar solo el backend con
`--proveedores` sin valores. El archivo de informe se escribe con permisos privados.

Se comprobó administración Linux real en los dos VPS. Reinicios de servidores,
cambios de firewall/SSH, actualizaciones globales y operaciones sobre datos o
servicios de producción quedan fuera del ensayo. Windows tiene contratos de
adaptador; requiere una aceptación operativa independiente sobre Windows Server.
El soporte de scripts SSH permite administrar otras funciones del sistema con los
permisos de la cuenta remota; esta validación no pretende probar cada comando del OS.
