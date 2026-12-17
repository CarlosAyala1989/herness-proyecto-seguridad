# CLI de IA locales desde Telegram y Slack

`/ia` en Telegram y `/hermes ia` en Slack permiten elegir Codex CLI, Antigravity CLI (`agy`) o Kiro CLI,
instalados en la misma máquina del bot, para administrar los servidores guardados por SSH. Cada CLI conserva su propia sesión,
cuota y catálogo. No hace falta instalar los tres para utilizar uno. Las
instrucciones se procesan con el proveedor y la cuenta del CLI elegido;
requieren conexión y cuota disponible en esa cuenta.

## Preparación

Verifica los CLI con el usuario que ejecuta `hermes-telegram` o `hermes-slack`.

```bash
command -v codex
codex --version
codex login status
codex debug models

command -v agy
agy --help
agy models

command -v kiro-cli
kiro-cli chat --help
kiro-cli chat --list-models --format json
```

Si falta la autenticación, ejecuta `codex login`, inicia `agy` interactivamente
o ejecuta `kiro-cli login`, según corresponda, desde una terminal. No envíes
credenciales al bot.

En el `.env` privado de Hermes configura las rutas de esa instalación:

```dotenv
HERMES_IA_HABILITADA=true
HERMES_EJECUTABLE_CODEX=/ruta/absoluta/bin/codex
HERMES_EJECUTABLE_ANTIGRAVITY=/ruta/absoluta/bin/agy
HERMES_EJECUTABLE_KIRO=/ruta/absoluta/bin/kiro-cli
HERMES_DIRECTORIO_TRABAJO_IA=/home/tu_usuario
HERMES_TIEMPO_LIMITE_IA_SEGUNDOS=1800
```

Los valores predeterminados son `codex`, `agy` y `kiro-cli`. Antigravity usa
`agy`, distinto del lanzador del IDE `antigravity`. Utiliza rutas absolutas
si el PATH del servicio no incluye esos ejecutables.

No basta con que el CLI exista en el PATH de tu terminal. El servicio también
debe encontrar Node.js si el CLI lo necesita. Añade su directorio al
`Environment=PATH=...` de una configuración complementaria de systemd. Mantén
el HOME del usuario que inició sesión en cada CLI; conserva `CODEX_HOME` si lo
usas. Reinicia el bot tras actualizar el código o su configuración.

El instalador genera Telegram con `NoNewPrivileges=false` para permitir usar
los privilegios ya preparados para esa cuenta. En instalaciones anteriores,
establece ese valor mediante `systemctl edit hermes-telegram`; para servicios
de usuario usa `systemctl --user edit hermes-telegram`. Recarga systemd y
reinicia la unidad correspondiente. Hermes no configura `sudo` sin contraseña.

## Modelos y esfuerzo

- **Codex:** requiere `debug models`, `exec`, `--ephemeral` y
  `--output-last-message`. El menú usa los modelos visibles y los niveles de
  `supported_reasoning_levels` devueltos por el CLI autenticado.
- **Antigravity:** requiere `agy models` con identificador/nombre separados
  por tabulador y entrada/salida `stream-json`. Hermes agrupa las variantes
  `-low`, `-medium`, `-high`, `-xhigh` y `-max` de cada modelo y ofrece solamente
  las publicadas por tu cuenta. Al ejecutar elige la variante correspondiente
  y pasa `--effort`, evitando combinaciones contradictorias. Los modelos sin
  variantes de esfuerzo no muestran ese selector.
- **Kiro:** requiere ACP V3 (`kiro-cli acp --agent-engine v3`) y salida
  `stream-json` de tareas V3 con evento final `runFinished`. Hermes consulta
  `initialize` y `session/new` sin enviar instrucciones al modelo: lee las
  opciones de modelo y sus metadatos `hasEffort`/`effortLevels`. Solo los modelos
  que anuncian niveles configurables muestran selector de esfuerzo; el nivel
  interno `default` no se ofrece. Las tareas reciben `--model` y, cuando
  corresponde, `--effort`. No se mantiene una lista fija de modelos de Kiro.

Referencias oficiales: [Codex CLI](https://developers.openai.com/codex/cli/reference/),
[Antigravity headless](https://antigravity.google/docs/cli/headless/),
[esfuerzo en Antigravity](https://antigravity.google/docs/cli/commands/effort),
[Kiro ACP](https://kiro.dev/docs/cli/acp/),
[Kiro headless](https://kiro.dev/docs/cli/headless/) y
[esfuerzo en Kiro](https://kiro.dev/docs/models/effort/).

## Uso en Slack

Configura [el propietario de IA en Slack](slack.md#ia-en-slack) y usa
`/hermes ia` por mensaje directo. Elige las opciones en los menús y antepone
`/hermes ia` a cada instrucción. Los subcomandos `estado`, `modelos`, `detener`
y `salir` se usan con ese mismo prefijo.

## Uso en Telegram

1. `/ia`: elige Codex CLI, Antigravity CLI o Kiro CLI.
2. Pulsa un modelo y después un esfuerzo admitido, si es configurable.
3. Envía `/ia <instrucción>` o escribe un mensaje normal.
4. `/ia estado`: muestra CLI, modelo, esfuerzo, directorio y estado de ejecución.
5. `/ia modelos`: cambia la selección; los menús caducan a los cinco minutos.
6. `/ia detener`: termina la tarea activa y los procesos de su grupo.
7. `/ia salir`: deja de dirigir mensajes normales al CLI de IA.

Ejemplo después de elegir CLI, modelo y, cuando corresponda, esfuerzo:

```text
/ia Consulta la versión del sistema y el espacio libre sin cambiar archivos.
```

Cada proceso admite una tarea a la vez, aunque cambies de CLI. Cada instrucción
comienza una ejecución independiente sin historial persistido por Hermes.
Los CLI pueden guardar sus propias sesiones; Hermes no las reanuda. La
selección se pierde al reiniciar el bot. Las respuestas de más de 3900
caracteres llegan como archivo Markdown con el nombre del CLI; se limita la
respuesta entregada a 64 KiB. La captura estructurada de Antigravity y Kiro
admite hasta 2 MB de eventos antes de detenerse con un error comunicable.

## Permisos y alcance

Codex recibe `--dangerously-bypass-approvals-and-sandbox`. Antigravity recibe
`--dangerously-skip-permissions`; Kiro recibe `--v3`, `--no-interactive`,
`--trust-workspace` y `--trust-all-tools`. Las herramientas se autorizan
sin confirmaciones adicionales de Hermes. Cada instalación conserva sus
políticas y restricciones organizativas.

Las tareas tienen acceso a archivos, programas y red con los permisos del
usuario del servicio; no equivale a root ni evita los requisitos de sudo.
Los agentes se ejecutan en un espacio temporal del anfitrión; sus herramientas
operan por SSH sobre los servidores registrados. La selección del chat orienta
el destino, pero un servidor nombrado expresamente puede ser distinto. Los scripts
SSH avanzados usan los permisos de la cuenta remota y no están confinados a raíces SFTP. Detenerlas o alcanzar el plazo no deshace cambios; procesos
desacoplados o trabajos ya enviados pueden continuar fuera del grupo terminado.

Cada interacción exige chat privado, identidad autorizada en el canal, vínculo activo,
cuenta activa y rol administrador. Se vuelve a comprobar la autorización antes de
entregar el resultado. Inicio, final, error e interrupción quedan auditados
con CLI, modelo y esfuerzo, sin guardar prompts ni respuestas. Por compatibilidad,
la acción de auditoría mantiene el nombre histórico `codex_ia`.

Hermes entrega solo la respuesta final de la salida estructurada de Antigravity
y Kiro, sin eventos internos ni diagnósticos. Los argumentos se pasan sin shell
y las instrucciones por stdin. El proceso no hereda los tokens `HERMES_*`;
el acceso al sistema sigue permitiéndole leer los archivos accesibles para esa cuenta.

## Administración de los servidores guardados por SSH

`/ia` y `/hermes ia` abren una sesión local de herramientas ligada a la identidad
administrativa del canal de origen. Cada petición vuelve a comprobar el vínculo, la cuenta,
el rol y los permisos. No requiere `configurar-cliente` ni iniciar el proceso HTTP.
Hermes usa las claves y la verificación de host del inventario; el agente no recibe
credenciales SSH. La selección del chat orienta referencias como «este servidor»;
un nombre explícito como VPS-M o VPS-G prevalece sobre esa selección.

El prompt común está versionado en
[`sistema_ia.md`](../aplicacion/recursos/sistema_ia.md). Se carga como instrucciones
`developer_instructions` de Codex, regla `AGENTS.md` siempre activa de Antigravity y
prompt del agente `hermes-operador` de Kiro. Cada tarea tiene un espacio temporal;
las reglas se cargan una sola vez por el mecanismo pertinente de cada proveedor.

La herramienta ofrece inventario, acciones normalizadas, consultas de monitoreo y
scripts SSH explícitos. El permiso `ejecutar_comandos_ssh` de la revisión `0013`
autoriza la vía avanzada; cada script exige `--confirmar`. El propietario autoriza
la tarea con su solicitud, y el agente debe respetar el alcance de esa solicitud.

Las conexiones se reutilizan durante la tarea, con concurrencia acotada entre
servidores y ejecución serial por servidor. Al finalizar o detener la tarea se
revoca la capacidad y se cierran clientes y conexiones. Detenerla no revierte
cambios ni garantiza terminar trabajos remotos que se hayan desacoplado.

Ejemplos después de elegir CLI/modelo/esfuerzo:

```text
/ia Revisa CPU, RAM, discos y servicios fallidos de VPS-M y VPS-G. Solo diagnóstico.
/ia En VPS-M, comprueba la configuración de nginx y recárgalo si la validación pasa.
```

El CLI HTTP con `.secretos/cliente_ia.json` se conserva para operadores o agentes
externos. Consulta [herramientas de IA](herramientas_ia.md) y la
[validación real sobre los dos VPS](validacion_ia_ssh_2026_12_02.md).
