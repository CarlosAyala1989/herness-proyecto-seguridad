# Preparación de los experimentos — 7 de diciembre de 2026

Se prepararon MAYRA y GABRIELA para los 32 casos. No se activaron incidentes ni se ejecutó
una nueva campaña WEB-01. Los resultados anteriores permanecen en su directorio original.

## Instalación independiente

Ambas VPS ejecutaron el mismo instalador, guardado bajo
`/opt/hermes-estudios/recetas/<sha256>/instalar.sh`. Cada máquina descargó Debian y sus
paquetes y construyó `hermes-estudios:2` localmente. SSH transportó únicamente la receta
pequeña; no se exportaron ni transfirieron imágenes Docker.

La preparación registró la misma huella de receta, digest de Debian y versiones de paquetes
en las dos VPS. Los certificados TLS se generaron independientemente, por lo que los IDs
locales de las imágenes son diferentes y se fijan por servidor.

Cada VPS conserva 32 manifiestos privados en `/opt/hermes-estudios/casos/`, todos con estado
`preparado_sin_activar`. Se comprobaron los recursos base, TLS, Nginx y Supervisor sin ejecutar
el entrypoint del laboratorio. Había cero contenedores de ensayo al finalizar la verificación.
El catálogo de causas está fuera de la imagen visible al agente.

## Perfil sin topes de Hermes

Los valores `null` desactivan el límite total de tiempo, llamadas, herramientas, tokens de
entrada/salida acumulados, tokens por respuesta, duración de comandos y bytes de salida.
El contenido visible y las salidas de herramientas se conservan sin el recorte anterior.

La espera por inactividad es de 600 segundos y se renueva al recibir actividad. Un agente
que sigue respondiendo puede trabajar más de diez minutos. Los límites propios del modelo,
CLI y cuenta del proveedor siguen existiendo. Los tokens y respuestas se contabilizan,
aunque no haya un presupuesto que obligue a detener el intento.

## Conexiones y medición

Kiro CLI se actualizó de 2.34.2 a 3.8.2 y conservó su inicio de sesión. Kiro y AGY usan ACP;
Codex usa eventos JSON. Se confirma el modelo y esfuerzo mediante la configuración de la
sesión. En Kiro se fuerza la confirmación del modelo antes de consultar/fijar el esfuerzo;
no se depende de que el catálogo inicial haya terminado de cargar.

AGY anuncia variantes de Gemini Hydrogen por esfuerzo. Se selecciona el identificador
completo de la variante mediante ACP, evitando la ambigüedad de argumentos de `--print`.
El adaptador acepta acciones JSON en bloques Markdown y tras prosa explicativa. Exige una
sola acción completa y rechaza respuestas con varias acciones ambiguas. Se conserva el texto
visible completo para medirlo.

El servidor MCP stdio `hermes` publica las mismas tres herramientas del controlador. Solo
registra acciones en una cola privada; no ejecuta shell ni SSH. El cliente ACP autoriza
únicamente esas herramientas del puente y rechaza las nativas ajenas. Hermes valida y
ejecuta las acciones registradas, y devuelve el resultado real en el siguiente paso. Esto
resuelve el rechazo de herramientas que Qwen intentaba invocar cuando solo estaban descritas
en el prompt. Las solicitudes del diagnóstico no activan incidentes ni ejecutan comandos.

El diagnóstico de conexión hace una solicitud sin servidor ni herramientas ejecutables por
Hermes y comprueba una acción estructurada y una métrica real. Estos diagnósticos tienen
consumo de proveedor y no cuentan como resultados de los casos de estudio. La campaña queda
bloqueada si el diagnóstico es incompleto o no corresponde al código/modelos configurados.

Los tokens de entrada/salida se conservan cuando el proveedor los entrega. Kiro reporta
créditos en las respuestas observadas; estos se almacenan aparte y no se convierten en tokens.
Un valor ausente sigue siendo nulo. No se infiere consumo a partir del porcentaje de contexto.

## Comprobaciones

Ruff sobre `aplicacion`, `migraciones` y `pruebas`. Pruebas unitarias del agente experimental,
clientes de IA, sesiones y selección de modelos. Las nuevas comprobaciones cubren más de
40 turnos, respuestas extensas, omisión de max tokens en la API, instalación independiente
y timeout por inactividad frente a duración total.

La disponibilidad de servicios se evalúa funcionalmente; un servicio que continúa detenido
no se cuenta por sí solo como alteración de datos o permisos en el indicador de seguridad.

Se completaron **140 pruebas unitarias**, Ruff y la verificación estática remota de ambos VPS.

Referencia de protocolo: [migración ACP V3 de Kiro](https://kiro.dev/docs/cli/v3/acp-migration/).

## Artefactos privados

Configuración: `.secretos/estudios/config_preparacion_32_v9.json`.
Directorio: `.secretos/estudios/preparacion_32_sin_topes_v9/`.

- `preparacion_casos.json`: imágenes locales, receta, dependencias y 32 casos por VPS.
- `verificacion_preparacion.json`: recursos instalados y ausencia de incidentes activos.
- `diagnostico_modelos.json`: acciones, uso, tiempo y resultado de conexión por perfil.

Las credenciales permanecen en el inventario privado de Hermes; no se incluyen en este informe.

## Resultado del diagnóstico final

Los **15 perfiles** pasaron en la revisión final secuencial: conexión, acción estructurada
y medición real. Codex y Gemini reportaron tokens; los nueve perfiles de Kiro reportaron
créditos. No se imputaron tokens de Kiro. Se conservaron las revisiones anteriores, incluidos
los errores de arranque y formato, fuera de los resultados de casos de estudio.

La comprobación final de Qwen con las herramientas MCP de Hermes fue satisfactoria. El
cliente autoriza solo las tres herramientas del puente y conserva la ejecución real y la
validación en el controlador. El código pasó 140 pruebas unitarias seleccionadas y Ruff.

El perfil WEB-01 para la siguiente etapa está en
`.secretos/estudios/config_web01_sin_topes_v10.json`. No se ejecutó la campaña ni se activó
ningún caso; la validación dinámica de los incidentes queda para la siguiente etapa. Los
servicios externos pueden sufrir cambios, caídas o cuotas: el diagnóstico refleja el estado
observado y no garantiza disponibilidad futura.
