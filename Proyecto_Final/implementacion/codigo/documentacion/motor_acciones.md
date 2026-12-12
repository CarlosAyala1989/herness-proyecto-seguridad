# Motor de acciones controladas

El motor recibe códigos del catálogo y parámetros estructurados. Las operaciones
ordinarias usan comandos internos de los adaptadores. La acción avanzada
`ejecutar_comando_ssh` admite un script explícito para administrar el sistema,
con un permiso exclusivo, confirmación, límites y auditoría del hash. Tanto los
operadores como los agentes recorren las mismas verificaciones del backend.

## Flujo de ejecución

```text
solicitud autenticada
        │
        ▼
catálogo inmutable ── acción desconocida ──► rechazo controlado
        │
        ▼
permiso persistente ── permiso ausente ────► 403 y auditoría
        │
        ▼
inventario y validación exacta de parámetros
        │
        ▼
confirmación, cuando la acción es sensible
        │
        ▼
adaptador Linux o Windows Server
        │
        ▼
transporte SSH seguro y resultado normalizado
        │
        ▼
auditoría por usuario, servidor, canal y resultado
```

El fallo de validación, la falta de confirmación y los errores de ejecución
también dejan un registro cuando ya se identificaron el usuario y el servidor.
Los parámetros y la salida remota no se copian al detalle de auditoría.

## Catálogo disponible

| Código | Permiso | Parámetros | Confirmación | Resultado normalizado |
| --- | --- | --- | --- | --- |
| `ejecutar_comando_ssh` | `ejecutar_comandos_ssh` | Script de hasta 16000 caracteres, plazo de 1–300 s y salida de 1024–65536 bytes. | Sí | stdout, stderr, código de salida y éxito/fallo. |
| `obtener_capacidad` | `consultar_diagnostico` | Ninguno | No | CPU, RAM total/disponible, swap y almacenamiento en bytes. |
| `listar_procesos` | `ejecutar_acciones_lectura` | Límite de 1–100 | No | PID, nombre, memoria, CPU acumulada e identidad de inicio. |
| `detener_proceso` | `gestionar_procesos` | PID, identidad de inicio y `forzar` opcional | Sí | Señal enviada o proceso finalizado. |
| `consultar_red` | `consultar_diagnostico` | Límite de 1–100 | No | Puertos TCP/UDP en escucha. |
| `listar_servicios_fallidos` | `consultar_servicios` | Límite de 1–100 | No | Unidades fallidas o servicios automáticos detenidos. |
| `consultar_eventos` | `consultar_registros` | Límite de 1–100 | No | Eventos recientes acotados. |
| `obtener_identidad` | `ejecutar_acciones_lectura` | Ninguno | No | Usuario remoto y nombre del equipo. |
| `consultar_proceso` | `ejecutar_acciones_lectura` | `id_proceso`, entero entre 1 y 4 194 304 | No | Identificador y nombre del proceso. |
| `reiniciar_servidor` | `reiniciar_servidor` | Ninguno | Sí | Reinicio programado con 60 segundos de margen. |
| `obtener_diagnostico` | `consultar_diagnostico` | Ninguno | No | Disponibilidad, CPU, RAM, disco, actividad, sistema, versión y equipo. |
| `consultar_servicio` | `consultar_servicios` | `nombre_servicio` validado | No | Estado común, estado nativo e inicio automático. |
| `iniciar_servicio` | `gestionar_servicios` | `nombre_servicio` validado | Sí | Estado del servicio después del inicio. |
| `detener_servicio` | `gestionar_servicios` | `nombre_servicio` validado | Sí | Estado del servicio después de la detención. |
| `reiniciar_servicio` | `gestionar_servicios` | `nombre_servicio` validado | Sí | Estado del servicio después del reinicio. |
| `listar_usuarios_sistema` | `consultar_usuarios_sistema` | Ninguno | No | Cuentas, identificadores, estados, protección y grupos. |
| `crear_usuario_sistema` | `gestionar_usuarios_sistema` | Cuenta y nombre visible opcional | Sí | Cuenta inicialmente deshabilitada. |
| `cambiar_grupo_usuario_sistema` | `gestionar_usuarios_sistema` | Cuenta, grupo, operación y excepción protegida | Sí | Pertenencia actualizada. |
| `bloquear_usuario_sistema` | `gestionar_usuarios_sistema` | Cuenta y excepción protegida | Sí | Cuenta bloqueada o deshabilitada. |
| `desbloquear_usuario_sistema` | `gestionar_usuarios_sistema` | Cuenta y excepción protegida | Sí | Cuenta desbloqueada o habilitada. |
| `eliminar_usuario_sistema` | Dos permisos de gestión y eliminación | Cuenta y excepción protegida | Sí | Cuenta eliminada. |

Linux usa herramientas del sistema y Windows Server invoca PowerShell de forma
no interactiva. Ambos adaptadores producen los mismos campos de respuesta. Un
sistema operativo distinto al declarado en el inventario se rechaza antes de
considerar válida la operación.

## Uso desde la API local

Inicia Hermes en `127.0.0.1` y consulta el catálogo visible para el usuario:

```bash
curl --user administrador_local \
  http://127.0.0.1:8000/api/v1/acciones
```

Obtén la identidad de un servidor ya registrado:

```bash
curl --user administrador_local \
  --header 'Content-Type: application/json' \
  --data '{}' \
  http://127.0.0.1:8000/api/v1/servidores/1/acciones/obtener_identidad
```

Obtén el diagnóstico completo con una única conexión controlada:

```bash
curl --user administrador_local \
  --header 'Content-Type: application/json' \
  --data '{}' \
  http://127.0.0.1:8000/api/v1/servidores/1/acciones/obtener_diagnostico
```

Consulta un proceso mediante un identificador numérico:

```bash
curl --user administrador_local \
  --header 'Content-Type: application/json' \
  --data '{"parametros":{"id_proceso":1}}' \
  http://127.0.0.1:8000/api/v1/servidores/1/acciones/consultar_proceso
```

La respuesta contiene servidor, sistema operativo, acción, estado, datos
normalizados y duración. No expone la orden remota ni la salida de error.

La misma acción puede dirigirse a IDs, un grupo o todos los servidores activos
mediante `POST /api/v1/acciones-multiples/{codigo_accion}`. La forma de los
selectores, los límites y la respuesta consolidada se documentan en
`operaciones_multiples.md`.

La consulta de un servicio usa el nombre interno, no el nombre visible:

```bash
curl --user administrador_local \
  --header 'Content-Type: application/json' \
  --data '{"parametros":{"nombre_servicio":"ssh.service"}}' \
  http://127.0.0.1:8000/api/v1/servidores/1/acciones/consultar_servicio
```

Las mutaciones utilizan el mismo cuerpo y además requieren
`"confirmar": true`. Consulta `servicios.md` y `usuarios_sistema.md` antes de
conceder privilegios a la cuenta remota.

## Operación sensible de reinicio

`reiniciar_servidor` programa un reinicio real. Se rechaza si el cuerpo no
incluye `"confirmar": true`, aunque el usuario tenga permiso. La forma de la
solicitud es:

```json
{
  "confirmar": true
}
```

No ejecutes esta acción sobre el Ubuntu anfitrión ni sobre otra máquina sin una
ventana de mantenimiento acordada. Las pruebas automatizadas usan un transporte
simulado y no reinician el sistema local.

## Respuestas y controles

- `401`: faltan credenciales válidas para la API local.
- `403`: el usuario no posee el permiso específico.
- `404`: no existe el servidor solicitado.
- `400`: falta la confirmación de una acción sensible.
- `422`: el código de la ruta o el cuerpo no cumple el contrato; los parámetros
  específicos inválidos se devuelven como un error controlado del motor.
- Los códigos desconocidos nunca se interpretan como órdenes.
- Los campos adicionales están prohibidos tanto en la solicitud como en el
  esquema particular de cada acción.
- La ejecución conserva los plazos, límites de salida y verificaciones de host
  definidos por el transporte SSH del hito 3.

## Comprobaciones realizadas en el laboratorio

Las acciones de lectura se ejecutaron a través del backend común contra el
Ubuntu anfitrión por OpenSSH en `127.0.0.1`. Se verificaron la identidad remota,
el proceso con identificador 1 y el diagnóstico real. Los datos temporales del
inventario se eliminaron al terminar.

No hay una máquina virtual Windows Server disponible en este laboratorio. El
adaptador PowerShell y la normalización se validan mediante pruebas automatizadas,
pero no se afirma una conexión real a Windows. Esa prueba queda pendiente de una
máquina de laboratorio autorizada.

## Extensión en hitos posteriores

Una operación nueva debe incorporar su código al catálogo, un esquema de
parámetros estricto, un permiso persistente cuando corresponda y una
implementación en ambos adaptadores. Telegram ya convierte la interacción del
usuario en estas solicitudes sin contener órdenes SSH ni reglas de autorización
propias. Slack usa actualmente el mismo contrato y tampoco contiene órdenes del
sistema.
