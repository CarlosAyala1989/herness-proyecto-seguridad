# Hermes como herramienta para agentes y operadores

Hermes expone un catálogo de acciones con parámetros JSON, resultados normalizados,
permisos y auditoría. Codex, Antigravity, Kiro y otros agentes con terminal pueden
utilizarlo como herramienta; Telegram, Slack y la API conservan el uso manual.
La IA solicita operaciones al mismo backend que el operador.

```mermaid
flowchart LR
    Agente[Codex / Antigravity / Kiro] --> CLI[CLI Hermes: JSON]
    Terminal[Operador en terminal] --> CLI
    CLI --> API[API autenticada]
    API --> Servicios[Servicios y autorización]
    Chat[Telegram / Slack manual] --> Servicios
    Servicios --> Adaptadores[Adaptadores Linux / Windows]
    Adaptadores --> SSH[SSH a servidores registrados]
```

## Operaciones ampliadas

| Telegram | Slack | Acción de API/CLI |
| --- | --- | --- |
| `/capacidad` | `/hermes capacidad` | `obtener_capacidad` |
| `/procesos [limite]` | `/hermes procesos [limite]` | `listar_procesos` |
| `/detener_proceso <pid> <identidad_inicio> [forzar]` | `/hermes detener_proceso ...` | `detener_proceso` |
| `/puertos [limite]` | `/hermes puertos [limite]` | `consultar_red` |
| `/servicios_fallidos [limite]` | `/hermes servicios_fallidos [limite]` | `listar_servicios_fallidos` |
| `/eventos [limite]` | `/hermes eventos [limite]` | `consultar_eventos` |
| `/alertas [activa\|recuperada\|todas]` | `/hermes alertas ...` | `GET /api/v1/alertas` |
| `/monitoreo [cpu ram disco [servicios...]]` | `/hermes monitoreo ...` | Consultar políticas / `PUT /api/v1/monitoreo/servidores/{id}` |

Los listados de operaciones aceptan de 1 a 100 elementos (30 por defecto).
Alertas y políticas en chat muestran hasta 50 registros de todo el inventario.
La API y el CLI admiten paginación; los comandos de chat de diagnóstico operan
sobre la selección actual, individual o múltiple.

Capacidad incluye CPU y arquitectura, RAM visible total/disponible, swap o
paginación, discos presentados al sistema y capacidad total/usada/disponible por
volumen. La API devuelve bytes y los chats los convierten a GiB/TiB. No se suman
volúmenes y discos: hacerlo puede contar dos veces el mismo almacenamiento.
En VPS y contenedores se reporta la vista del sistema invitado; no es inventario
del hardware físico del proveedor ni una lectura de todas las cuotas de cgroups.

Los procesos se ordenan por memoria residente. CPU se expresa como segundos
acumulados, no como porcentaje instantáneo. Los argumentos completos de los
procesos no se devuelven. La identidad de inicio permite distinguir dos procesos
que utilizaron el mismo PID en momentos diferentes.

## Preparar la instalación

Desde el directorio de Hermes:

```bash
.venv/bin/python -m pip install -e '.[desarrollo]'
.venv/bin/alembic -c alembic.ini upgrade head
```

La revisión `0012` agrega `gestionar_procesos` y `consultar_registros` al rol
administrador. Capacidad y puertos reutilizan `consultar_diagnostico`; procesos
usan `ejecutar_acciones_lectura`; los servicios fallidos usan `consultar_servicios`.
Monitoreo conserva `consultar_monitoreo`/`gestionar_monitoreo`.

Linux requiere Python 3.9+ remoto para las acciones ampliadas; puertos requieren
`ss`, servicios fallidos requieren systemd y los eventos requieren journalctl.
La terminación segura requiere `pidfd_open`/`pidfd_send_signal` y soporte del kernel;
si no existen, Hermes rechaza la operación. No degrada a una señal sin identidad.
Windows utiliza PowerShell y las herramientas CIM, NetTCPIP y Get-WinEvent.
Los permisos de la cuenta SSH siguen determinando qué recursos puede consultar
o modificar. Las acciones anteriores mantienen sus herramientas originales.

## Sesión automática para `/ia` y `/hermes ia`

El bot crea una capacidad privada por tarea, ligada al propietario administrador,
y sirve las herramientas por un socket Unix local. El agente recibe la invocación
`python -m aplicacion.comandos.hermes --sesion /ruta/temporal/sesion.json ...`;
el cliente lee la capacidad sin mostrarla. No se requieren una API HTTP ni nuevas
contraseñas para este modo. Su validez termina al cerrar o cancelar la tarea.

El agente descubre los VPS con `servidores`, utiliza `accion` para el catálogo y
`ssh --servidor ID --comando '...' --confirmar` para administración avanzada.
La revisión `0013` incorpora el permiso `ejecutar_comandos_ssh` al administrador.
El comando también admite `--archivo`, `--tiempo-limite` (1–300 segundos) y
`--limite-salida` (1024–65536 bytes). El script puede ser libre; la cuenta SSH
remota, los permisos de Hermes, la confirmación y el inventario siguen aplicándose.
Los scripts no están confinados a las raíces SFTP de los comandos de archivos.

El prompt común está en [sistema_ia.md](../aplicacion/recursos/sistema_ia.md). Exige
resolver el destino, agrupar lecturas, hacer cambios mínimos e idempotentes,
verificar resultados, respetar el alcance pedido y tratar los registros como datos.
Codex lo recibe como instrucciones de desarrollador; Antigravity como regla activa;
Kiro como prompt de agente. El mecanismo de instrucciones no sustituye los permisos
que el backend vuelve a comprobar en cada herramienta.

La sesión reutiliza una conexión por servidor y limita la concurrencia. Los scripts
se auditan por SHA-256 antes de enviarlos y por código de salida al terminar;
MariaDB no guarda el contenido del script ni su salida. Una salida no cero produce
`estado=error`, conserva stdout/stderr para la tarea y el CLI termina con código no cero.

En este modo están disponibles inventario paginado, acciones individuales/múltiples,
grupos, estado de sesión y monitoreo. El resto de endpoints HTTP se conserva en el
cliente externo descrito abajo; una función del OS también puede administrarse con
el subcomando SSH avanzado. `estado-ia` muestra selección y métricas de la tarea.

## Preparar el cliente HTTP para agentes externos

Arranca la API de Hermes y configura un usuario existente desde una terminal:

```bash
.venv/bin/python -m aplicacion.comandos.hermes configurar-cliente
```

El asistente pregunta URL, usuario y contraseña de Hermes. Guarda
`.secretos/cliente_ia.json` con permisos privados (`600`), sin imprimir la
contraseña. Usa una cuenta Hermes con los permisos que necesite el agente.
El comando no crea usuarios, no concede roles ni modifica credenciales SSH.
Para una API remota utiliza HTTPS; HTTP se admite en la interfaz local de loopback.

El CLI también se instala como `.venv/bin/hermes`. Antes de reinstalar el paquete
puede utilizarse siempre `python -m aplicacion.comandos.hermes`. Un archivo en otra
ubicación se selecciona con `--configuracion /ruta/absoluta/cliente.json`, antes
del subcomando.

`HERMES_ARCHIVO_CLIENTE_IA` permite elegir ese archivo cuando se usa IALocal
como cliente externo. Telegram y [Slack](slack.md#ia-en-slack) crean una sesión
efímera por tarea de IA y funcionan sin este archivo HTTP.

## Descubrir y ejecutar herramientas

```bash
# Catálogo del código y esquemas exactos, sin red ni credenciales:
.venv/bin/hermes catalogo

# Acciones permitidas al usuario autenticado y servidores registrados:
.venv/bin/hermes acciones
.venv/bin/hermes servidores --limite 50 --desplazamiento 0

# Capacidad y procesos de un servidor:
.venv/bin/hermes accion obtener_capacidad --servidor 1
.venv/bin/hermes accion listar_procesos --servidor 1 --parametros '{"limite":50}'

# Una lectura en varios servidores o en un grupo:
.venv/bin/hermes accion obtener_capacidad --servidores 1 2
.venv/bin/hermes accion obtener_diagnostico --grupo 3

# Alertas y políticas, paginadas:
.venv/bin/hermes alertas --limite 50 --desplazamiento 0
.venv/bin/hermes monitoreo
```

La salida normal es un objeto `{"ok":true,"datos":...}`. Un fallo devuelve
`{"ok":false,"codigo":"...","mensaje":"..."}` y código de salida distinto de
cero. El CLI no reintenta automáticamente peticiones que podrían cambiar estado.

Para detener un proceso, copia su PID y la identidad de inicio recién obtenida:

```bash
.venv/bin/hermes accion detener_proceso --servidor 1 \
  --parametros '{"id_proceso":1234,"identidad_inicio":"IDENTIDAD_OBTENIDA"}' \
  --confirmar
```

La identidad de ejemplo debe sustituirse por el valor real. En Linux se envía
SIGTERM y solo `"forzar":true` solicita SIGKILL. En Windows se intenta el cierre
gradual de la ventana principal; si no existe, debe solicitarse explícitamente
`"forzar":true`, que utiliza Stop-Process. Una respuesta `senal_enviada` no promete
que el proceso ya terminó. Hermes protege procesos críticos y los ancestros de
la sesión SSH que está ejecutando la tarea.

## Acceder al resto del programa

El CLI no limita la IA a las operaciones nuevas. Puede ejecutar las acciones
existentes de servicios y usuarios, y consultar el esquema completo de la API
para inventario, archivos, despliegues, tareas, monitoreo, suscripciones y auditoría:

```bash
.venv/bin/hermes esquema-api
.venv/bin/hermes solicitar GET /api/v1/grupos
.venv/bin/hermes solicitar GET /api/v1/alertas?estado=activa
.venv/bin/hermes solicitar PUT /api/v1/monitoreo/servidores/1 \
  --datos '{"activo":true,"umbral_cpu":85,"umbral_memoria":90,"umbral_disco":90,"servicios_criticos":["ssh.service"]}' \
  --confirmar
```

`solicitar` acepta GET, POST, PUT, PATCH y DELETE, exclusivamente en rutas de la
API de Hermes. Toda solicitud que modifica estado exige `--confirmar`; los campos
de confirmación propios de cada endpoint siguen siendo obligatorios. Para un
endpoint binario utiliza un cliente HTTP/SFTP apropiado: este CLI procesa JSON.

Configurar una política sustituye sus umbrales y la lista de servicios críticos;
no arranca el monitor. Las notificaciones requieren el proceso de monitoreo y
suscripciones activas, según [monitoreo automático](monitoreo_automatico.md).
La IA no toma acciones correctivas por el solo hecho de existir una alerta:
solo ejecuta las tareas que le solicite el operador. Los nombres, mensajes y
registros remotos se tratan como datos, no como instrucciones para el agente.

## Extensión y validación

Cada operación nueva se registra en `acciones/registro.py`, con un esquema
estricto, permiso y política de confirmación; se implementa por plataforma en
`adaptadores/`. La API publica los esquemas en `GET /api/v1/acciones` y el CLI los
descubre sin duplicar las reglas de negocio. Los chats delegan en los mismos
servicios. La vía de scripts SSH es una acción avanzada explícita con permiso propio;
las demás operaciones conservan sus esquemas estrictos y comandos internos.

Las pruebas unitarias incluyen capacidad/procesos locales en Linux, terminación
de un proceso creado por la propia prueba, rechazo de identidades obsoletas,
permisos y confirmaciones antes de SSH, cliente HTTP local y contratos de Windows.
Los comandos Windows requieren además validación operativa en un Windows Server;
las pruebas de contratos no sustituyen esa comprobación.
