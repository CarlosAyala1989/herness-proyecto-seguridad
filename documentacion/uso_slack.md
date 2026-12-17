# Usar Hermes desde Slack

## Activación de esta instalación

Configuración realizada el 14 de diciembre de 2026 en
`/VMQEMU/proyecto-seguridad-hernes` para el espacio **Seguridad de TI**
(`T0CSFET9TD0`). El usuario local disponible es `administrador_local`.

Estado: **conectado y probado**. La app `A0CSDP5NNT0` está instalada, ambos
tokens están guardados en `.env` con permisos `600`, Socket Mode está conectado
y la pestaña de mensajes permite enviar comandos. Carlos Ayala
(`U0CS9DJSCBD`) está vinculado a `administrador_local`.

Abre [el mensaje directo con Hermes](https://app.slack.com/client/T0CSFET9TD0/D0CSHKANVRP)
y envía `/hermes ayuda` para empezar. La vinculación y las credenciales ya están
configuradas: no necesitas repetirlas para el uso diario.

El proceso funciona como servicio de usuario `hermes-slack.service`, habilitado
para inicio automático. Esta cuenta tiene `Linger=yes`, por lo que el servicio
puede mantenerse activo sin una sesión gráfica abierta. El equipo debe estar
encendido, con Internet y MariaDB disponible.

```bash
systemctl --user status hermes-slack.service
systemctl --user restart hermes-slack.service
journalctl --user -u hermes-slack.service -n 50 --no-pager
```

La unidad local está en
`/home/carlos-daniel/.config/systemd/user/hermes-slack.service`.

## Configurar las credenciales

En [Slack API → Your Apps](https://api.slack.com/apps), crea la app **Hermes**
con el [manifiesto del repositorio](../infraestructura/manifiesto_slack.ejemplo.yaml)
y selecciona el espacio de trabajo correcto. Revisa estos permisos:

| Credencial | Permisos | Uso |
| --- | --- | --- |
| Bot, prefijo `xoxb-` | `commands`, `chat:write`, `files:write` | Comando `/hermes`, respuestas y descargas |
| Aplicación, prefijo `xapp-` | `connections:write` | Conexión saliente mediante Socket Mode |

Instala la app en el espacio. El token del bot está en **OAuth & Permissions**.
En **Basic Information → App-Level Tokens**, genera el token de aplicación con
`connections:write`. Comprueba **Socket Mode** e **Interactivity & Shortcuts**.
En **App Home**, habilita **Messages Tab** y marca **Allow users to send Slash
commands and messages from the messages tab**.

Guarda los tokens únicamente en el `.env` de esta instalación:

```dotenv
HERMES_SLACK_HABILITADO=true
HERMES_TOKEN_BOT_SLACK=xoxb-REEMPLAZAR
HERMES_TOKEN_APLICACION_SLACK=xapp-REEMPLAZAR
```

Los valores anteriores son ejemplos. Mantén `.env` con permisos `600` y fuera
de Git. No necesitas un webhook público, Signing Secret ni Client Secret para
el proceso de Socket Mode que usa Hermes.

## Arrancar y vincular tu cuenta

En esta instalación el servicio ya está activo. Para iniciarlo tras detenerlo:

```bash
systemctl --user start hermes-slack.service
```

Como alternativa para otra instalación sin servicio, con MariaDB disponible,
inicia el proceso desde la raíz. No abras otra instancia mientras el servicio
esté activo:

```bash
cd /VMQEMU/proyecto-seguridad-hernes
.venv/bin/python -m aplicacion.interfaces.slack
```

En Slack, abre **Hermes** y usa su pestaña **Mensajes**. Ejecuta en el mensaje
directo:

```text
/hermes ayuda
```

Si tu identidad todavía no está autorizada, la respuesta muestra el ID del
espacio y tu ID de usuario. Vincúlalos desde una terminal local autorizada:

```bash
.venv/bin/python -m aplicacion.comandos.vincular_usuario_slack \
  --usuario administrador_local \
  --identificador-equipo T0CSFET9TD0 \
  --identificador-usuario U0CS9DJSCBD
```

Este comando documenta el vínculo de Carlos en esta instalación. Para otra
persona o espacio, sustituye los identificadores por los que muestre el bot.
La vinculación concede los permisos que ya tenga ese usuario Hermes; no uses
el nombre visible como identificador.

## Uso diario

Envía cada línea como un comando separado en el mensaje directo con Hermes:

```text
/hermes ayuda
/hermes servidores
/hermes seleccionar 895
/hermes seleccion
/hermes identidad
/hermes diagnostico
/hermes capacidad
```

`895` corresponde a `ubuntu-local` en la validación de esta instalación;
confirma siempre el identificador con `servidores`. `identidad` consulta
la cuenta remota del servidor seleccionado. `diagnostico` y `capacidad` consultan
su estado. La selección desaparece al reiniciar el bot.

| Necesidad | Comando de ejemplo |
| --- | --- |
| Ver grupos | `/hermes grupos` |
| Seleccionar un grupo | `/hermes seleccionar_grupo 2` |
| Ver procesos | `/hermes procesos` |
| Ver puertos | `/hermes puertos` |
| Consultar un servicio | `/hermes servicio hermes-prueba.service` |
| Consultar usuarios | `/hermes usuarios` |
| Consultar archivo permitido | `/hermes archivo_info /srv/hermes/intercambio/prueba.txt` |
| Descargar archivo permitido | `/hermes descargar_archivo /srv/hermes/intercambio/prueba.txt` |
| Consultar alertas | `/hermes alertas` |
| Cancelar una operación | `/hermes cancelar` |

Los comandos sensibles, como reiniciar un servicio, requieren permiso y una
confirmación con botones. Comprueba la selección antes de confirmar. Usa
servicios de laboratorio para las primeras pruebas.

Slack entrega descargas autorizadas; las cargas se realizan por la API o
Telegram. El catálogo completo y las operaciones de despliegue están en
[la documentación de integración](slack.md).

## Ejecutar IA desde el mensaje directo

En esta instalación ya está habilitada para la cuenta vinculada de Carlos.
Envía `/hermes ia` y elige **Codex CLI → GPT-6-Luna → low**. Después puedes
enviar, por ejemplo, `/hermes ia Cuenta los servidores activos sin usar SSH`.
Cada instrucción debe empezar por `/hermes ia`. La IA puede ejecutar cambios
sin pedir otra confirmación, así que indica si deseas solo una consulta.

| Comando | Función |
| --- | --- |
| `/hermes ia estado` | Ver el modelo y si hay una tarea activa |
| `/hermes ia modelos` | Volver a elegir proveedor, modelo y esfuerzo |
| `/hermes ia detener` | Interrumpir la tarea sin deshacer cambios |
| `/hermes ia salir` | Borrar la selección de IA sin detener la tarea |

Si se reinicia el servicio, vuelve a elegir el modelo. Si Codex no aparece,
comprueba la sesión del CLI y el acceso a Node.js desde systemd. La instalación
local incorpora `/VMQEMU/node/bin` al PATH de `hermes-slack.service` mediante
`hermes-slack.service.d/ia.conf`. Consulta [la configuración de IA](slack.md#ia-en-slack)
para habilitarla en otro equipo.

## Resolver problemas

- **Comando desconocido:** comprueba que la app esté instalada en ese espacio
  y que su manifiesto incluya `/hermes`.
- **No responde o aparece `dispatch_failed`:** comprueba que el proceso de
  Slack siga activo, tenga acceso saliente a Internet y los dos tokens sean válidos.
- **No permite escribir al bot:** habilita la pestaña Messages en **App Home**
  y la opción que permite enviar comandos y mensajes desde esa pestaña.
- **Identidad no autorizada:** verifica el vínculo exacto `team_id:user_id` y
  que el usuario Hermes esté activo.
- **Sin servidores o permiso denegado:** revisa el inventario y los permisos
  de `administrador_local`; instalar la app no los crea.
- **No hay selección:** ejecuta otra vez `/hermes seleccionar <id>`.
- **Confirmación caducada:** repite el comando y revisa los nuevos botones.

Para revocar solamente tu acceso de Slack:

```bash
.venv/bin/python -m aplicacion.comandos.desvincular_usuario_slack \
  --usuario administrador_local
```

Para sustituir tokens, actualiza `.env`, reinicia el proceso Slack y revoca
los anteriores desde la administración de la app cuando los nuevos funcionen.

## Comprobaciones realizadas

Pasaron `ruff check aplicacion migraciones pruebas`,
`ruff format --check aplicacion migraciones pruebas` y las 25 pruebas de
`test_interfaz_slack.py` y `test_configuracion.py`.

También se verificó `auth.test` contra Slack, la conexión real de Socket Mode
y una conversación desde el navegador: antes de vincular la cuenta, `/hermes
ayuda` rechazó el acceso y mostró los identificadores; después, devolvió la
ayuda correctamente. `/hermes servidores` devolvió `ubuntu-local` (895),
`VPS-G` (897) y `VPS-M` (896).

### Selección de una VPS desde Slack

El 14 de diciembre de 2026 a las 12:11 (hora de Lima), se envió
`/hermes seleccionar 897` en el mensaje directo. Hermes confirmó:
`Servidor seleccionado: VPS-G (id 897).` La selección quedó en esa VPS.

### Identidad remota desde Slack

`/hermes identidad` devolvió el servidor `VPS-G`, sistema `Linux`, usuario
remoto `root` y equipo `vmi3767520`.

### Diagnóstico remoto desde Slack

`/hermes diagnostico` devolvió estado **Disponible**, CPU **2.33 %**, RAM
**5.92 %** y disco **3.0 %**. Son valores puntuales de esa consulta.

Estas consultas verificaron el recorrido real Slack → Hermes → VPS → Slack.
No se validaron mutaciones, transferencias ni botones de confirmación contra
Slack en esta sesión.

### Prueba de IA con Codex

El 16 de diciembre de 2026 se seleccionó **Codex CLI → GPT-6-Luna → low**
en el menú de Slack. A las 13:31 de Lima, Hermes respondió «Inventario
verificado: 3». El recuento coincidió con los registros activos en MariaDB.
La auditoría de Slack registró el inicio, una herramienta y la finalización
con éxito. La consulta se limitó al inventario, sin operaciones remotas.
