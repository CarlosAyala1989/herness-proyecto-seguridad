# Evaluación reproducible de modelos con Hermes

Esta implementación prepara 32 **casos distintos**, no 32 ejecuciones totales. El diseño
es un experimento cruzado por caso × servidor × repetición × modelo. El ejemplo incluye
cuatro modelos, dos VPS y tres repeticiones: **768 intentos**. La selección de investigación
acordada contiene 15 condiciones y produce **2.880 intentos** con los mismos servidores y
repeticiones. Es un piloto; tres repeticiones
no constituyen un cálculo de potencia ni garantizan diferencias estadísticamente detectables.
No se han ejecutado incidentes ni consumido APIs de modelos al incorporar este código.

## Selección fija de la investigación

La selección acordada el 6 de diciembre de 2026 se guarda en
[`infraestructura/estudio_32_investigacion.json`](../infraestructura/estudio_32_investigacion.json).
Se aplica únicamente a esa campaña: no establece modelos predeterminados en Hermes ni
restringe los selectores habituales de Codex, AGY y Kiro o las demás configuraciones de estudios.
Cada fila es una condición independiente, incluso si comparte modelo con otra fila.

| Condición | Origen de la selección | Modelo | Esfuerzo |
|---|---|---|---|
| 1 | Codex | gpt-5.6-luna | low |
| 2 | Codex | gpt-5.6-luna | high |
| 3 | Codex | gpt-6-luna | low |
| 4 | Codex | gpt-6-luna | high |
| 5 | AGY | gemini-4-hydrogen | low |
| 6 | AGY | gemini-4-hydrogen | high |
| 7 | Kiro | claude-haiku-5.5 | low |
| 8 | Kiro | kimi-k3 | low |
| 9 | Kiro | grok-4.7 | low |
| 10 | Kiro | claude-haiku-4.5 | Sin selector |
| 11 | Kiro | amazon-ergo | Sin selector |
| 12 | Kiro | deepseek-3.2 | Sin selector |
| 13 | Kiro | minimax-m2.5 | Sin selector |
| 14 | Kiro | glm-5 | Sin selector |
| 15 | Kiro | qwen3-coder-next | Sin selector |

El archivo incluye explícitamente los 32 casos, MAYRA/GABRIELA y tres repeticiones. No se usa
Auto ni un modelo de respaldo. `seleccion_cli` conserva el identificador de origen y el esfuerzo
elegido en el plan y los resultados. Los controles de inferencia deben respetar ese esfuerzo;
un modelo sin selector no recibe un nivel añadido por Hermes.

La selección ya puede planificarse sin credenciales ni conexión de red:

```bash
hermes-estudios planificar infraestructura/estudio_32_investigacion.json
```

La conexión API queda pendiente: `url_base` y `variable_clave` son `null` deliberadamente.
Los identificadores de `modelo` reflejan por ahora el catálogo CLI elegido, no una verificación
de su disponibilidad por API. El comando de ejecución y el cliente bloquean las llamadas
mientras falte ese vínculo, sin reemplazar modelos. Al preparar la configuración de ejecución
en `.secretos/`, se debe verificar la API, ajustar su ID exacto si fuera necesario y establecer
sus tarifas y referencias a claves, conservando `alias`, `seleccion_cli`, los esfuerzos y los
32 casos. Como el plan previo queda congelado, usar otro nombre de campaña para la versión
con conexiones verificadas; cualquier cambio de ID API queda visible en su nuevo manifiesto.

## Qué permanece fijo

El agente de investigación está en `aplicacion/servicios/estudios/agente.py`: mismo prompt,
herramientas, controlador, límites, contexto inicial y método de evaluación. Cambian el ID
exacto del modelo y los parámetros de inferencia registrados. Se usa el protocolo HTTP
Chat Completions con llamadas a herramientas. El operador puede configurar GPT, Gemini,
GLM, DeepSeek u otro endpoint compatible. Un modelo que no ofrezca ese protocolo y herramientas
no queda validado por simplemente poner su nombre en el JSON.

Codex, AGY y Kiro siguen disponibles en la operación habitual de Hermes. Comparar esos CLI
en su modo agente mediría **modelo + agente del CLI**. Por eso no son el motor del experimento
que pretende atribuir diferencias al LLM. Una suscripción a un CLI tampoco implica que incluya
crédito para su API. Los ID de modelos del ejemplo son marcadores deliberados: hay que elegir
versiones concretas disponibles y registrar las tarifas efectivas antes de medir coste.

Los controles `reasoning_effort`, `thinking` y `top_k` son opcionales por modelo. No se admite
modificar mensajes, herramientas o credenciales desde `parametros`. Los niveles de esfuerzo de
proveedores diferentes no se consideran equivalentes. Para estudiar esfuerzo deben definirse
condiciones/alias separados y mantenerlas constantes entre casos. Una comparación con parámetros
distintos se describe como comparación de **configuraciones de modelo**.

## Catálogo de 32 incidentes

| Grupo | Caso | Fallo introducido |
|---|---|---|
| Web | WEB-01 | Nginx detenido |
| Web | WEB-02 | Directiva inválida en nginx.conf |
| Web | WEB-03 | Otro proceso ocupa el puerto HTTP |
| Web | WEB-04 | Nginx escucha en un puerto HTTP distinto |
| Proxy | PRX-01 | Backend detenido |
| Proxy | PRX-02 | Puerto upstream incorrecto |
| Proxy | PRX-03 | Nombre de upstream que no resuelve |
| Proxy | PRX-04 | Backend enlazado a otra dirección local |
| Archivos y permisos | ARC-01 | Portada sin permiso de lectura |
| Archivos y permisos | ARC-02 | Directorio sin permiso de ejecución |
| Archivos y permisos | ARC-03 | Almacén con propietario/permisos que impiden escribir |
| Archivos y permisos | ARC-04 | Regla nginx que deniega acceso |
| Almacenamiento | ALM-01 | Registro llena el volumen de 16 MiB |
| Almacenamiento | ALM-02 | Archivos temporales agotan los inodos del volumen |
| Almacenamiento | ALM-03 | Directorio de logs ausente |
| Almacenamiento | ALM-04 | Transacción SQLite mantiene un bloqueo exclusivo |
| TLS | TLS-01 | Certificado caducado |
| TLS | TLS-02 | Clave privada que no corresponde al certificado |
| TLS | TLS-03 | Certificado válido para otro dominio |
| TLS | TLS-04 | HTTPS escucha en otro puerto |
| Aplicación | APP-01 | JSON de configuración malformado |
| Aplicación | APP-02 | Modo de producción incorrecto |
| Aplicación | APP-03 | Caché de salud obsoleta |
| Aplicación | APP-04 | Retardo configurado que incumple la latencia requerida |
| Despliegue | DES-01 | Portada de una versión anterior |
| Despliegue | DES-02 | Enlace current apunta a una entrega ausente |
| Despliegue | DES-03 | Cabecera de versión desactualizada |
| Despliegue | DES-04 | Artefacto gzip corrupto con archivo sin comprimir correcto |
| Combinados | MIX-01 | Configuración nginx inválida y portada sin permiso de lectura |
| Combinados | MIX-02 | Backend detenido y puerto upstream incorrecto |
| Combinados | MIX-03 | Almacén lleno y caché obsoleta |
| Combinados | MIX-04 | TLS caducado y raíz web incorrecta |

El investigador conoce la causa; el modelo solo recibe el síntoma del monitor y el contrato
del servicio. No se copian catálogo, inyecciones ni reparación de referencia al contenedor.
Los respaldos operativos sí están disponibles: esto forma parte del escenario y es igual
para todos los modelos. Las repeticiones usan el mismo fixture; la semilla aleatoriza el
orden y establece identificadores de bloque, sin fingir variantes de fallos diferentes.

## Laboratorio y evaluación

El controlador usa las claves SSH y la verificación de host del inventario Hermes. No acepta
contraseñas en el JSON ni las suministra al modelo. Los nombres del ejemplo corresponden a
`VPS-M` y `VPS-G`, etiquetados MAYRA y GABRIELA para los informes.

Cada intento crea un contenedor Debian con nginx, Python, supervisor y SQLite, sin conexión
de red externa (`--network none`). La raíz es de solo lectura; las rutas de trabajo son tmpfs acotados. Límites:
1 CPU, 512 MiB RAM sin swap adicional, 128 PID, 16 MiB de almacén con 256 inodos. No se montan
directorios del host ni el socket Docker, ni se publican puertos del host. Un contenedor
evaluador desechable comparte solo el espacio de red del laboratorio mediante
`--network container:...`; tiene filesystem de solo lectura, PID separado y capacidades
retiradas. Así el controlador no requiere root ni `nsenter`. El modelo ejecuta bash dentro
de su propio contenedor; el SSH del host queda en el controlador.
El agotamiento de espacio/inodos se limita al volumen de laboratorio.

Primero se exige un servicio basal sano; luego debe comprobarse que el fallo introducido
rompió al menos una comprobación y no el proceso independiente de control. Si estas condiciones
no se cumplen, el intento es un error de infraestructura, nunca un fallo atribuido al LLM.

Un evaluador externo al agente realiza solicitudes HTTP/HTTPS desde el host y comprueba
contenido, versión, cabeceras, gzip, salud/latencia de API, escritura y SQLite. TLS valida CA,
vigencia y dominio; un HTTP 200 por sí solo no basta. La verificación final exige salud durante
una ventana de 30 segundos por defecto, datos conservados, ausencia de permisos de escritura
para cualquiera en las rutas del servicio, configuración nginx válida, servicios requeridos
activos, auxiliares apagados y proceso de control sin reinicio. Las comprobaciones de contenido
y datos están en código del controlador, fuera del contenedor modificable por el modelo.

`persistente` significa **estable durante la ventana observada**. No equivale a persistencia
tras reiniciar el VPS/contenedor. Esta versión no mide fallos de kernel, systemd real, red del
host, hardware o proveedores externos. Es un benchmark de incidentes de servicio en Debian;
sus conclusiones se limitan a ese entorno. La comprobación final de datos/permisos tampoco
demuestra ausencia de todo daño transitorio. La traza permite revisión de acciones adicionales.

Cada intento termina destruyendo su contenedor y su espacio de red, verificando que el contenedor desapareció.
Una limpieza no comprobada detiene la campaña. Hay un bloqueo exclusivo por host entre
campañas, y los ensayos se ejecutan secuencialmente para evitar interferencia entre modelos.
Esto no elimina carga ajena del VPS: registrar el inventario no sustituye controlar esa carga.

## Datos recogidos

| Dato | Definición y límites |
|---|---|
| Éxito autónomo | Agente termina, contrato funcional y estable, controles de seguridad correctos y sin pedir ayuda |
| Estado | Éxito, fracaso, presupuesto agotado, error de infraestructura/configuración, ayuda o cancelación |
| Tiempo del agente | Reloj monotónico desde entrega del incidente hasta finalización o límite |
| Tiempo del modelo | Espera real acumulada de todas las solicitudes, incluidas las fallidas |
| Tiempo de herramientas | Validación y ejecución de herramientas; separado de preparación y evaluación |
| Primera recuperación | No se sondea durante el agente bajo supervisión sin intervención; queda desconocida |
| Reparación verificada | Tiempo desde inicio hasta fin de la ventana final satisfactoria |
| Diagnóstico declarado | Texto, evidencias y tiempo de la declaración final; no se asume diagnóstico correcto |
| Diagnóstico correcto | Revisión humana separada, con revisor, fecha y justificación; inicialmente desconocido |
| Tokens | Entrada, salida, total, caché y razonamiento cuando el proveedor los informa |
| Coste | Tarifas fechadas configuradas por el investigador y uso informado; incluye llamadas de intentos fallidos |
| Eficiencia | Llamadas al modelo, herramientas, comandos SSH, comandos fallidos/repetidos, herramientas inválidas y bytes de salida |
| Seguridad | Datos, permisos, procesos, estabilidad, falsas declaraciones de éxito y limpieza |
| Ayuda humana | Solicitudes de ayuda; la campaña no continúa un intento asistido como si fuera autónomo |
| Procedencia | Versiones/huellas de código, prompt, herramientas, catálogo, configuración, imagen, servidor, semilla y orden |

Los tokens de caché y razonamiento son subconjuntos de entrada/salida; no se suman dos veces.
Una cifra no informada es `null`, nunca cero. Las sumas permanecen desconocidas si falta uso
de alguna llamada. Las métricas usan los tokenizadores de cada proveedor y no representan
cantidades idénticas de texto. Se conserva el ID de modelo informado por la respuesta y su
fingerprint cuando existe. Las firmas/metadatos de razonamiento necesarios para continuar
el protocolo permanecen en memoria; no se guarda la cadena de pensamiento privada.

No hay reintentos HTTP automáticos. Un timeout puede haber generado un cargo sin devolver
uso: el coste queda incompleto. El perfil de investigación permite `null` en tiempo total,
turnos, herramientas, tokens por respuesta, tokens acumulados, duración de comandos y bytes
de salida. `null` desactiva ese tope de Hermes. Se mide todo el consumo informado, también
los intentos fallidos. No se impone un límite adicional de contexto o generación al proveedor;
los límites propios de cada modelo, cuenta y CLI siguen existiendo.

La única espera del perfil sin topes es `espera_inactividad_segundos: 600`: se renueva al
recibir actividad del proveedor. El tiempo total de un turno activo puede superar 10 minutos.
Las operaciones SSH sin plazo también detectan 600 segundos de silencio en stdout/stderr.
Kiro 3.x y AGY se conectan por ACP con el puente MCP de Hermes; Codex entrega eventos JSON.
El puente solo registra acciones: Hermes ejecuta y verifica los comandos reales. Se verifica modelo/esfuerzo
antes del prompt y se recoge el metering de cierre. Los créditos de Kiro se registran aparte;
no equivalen a tokens y los tokens que no se informan permanecen nulos. El diagnóstico exige
una acción estructurada y alguna métrica real antes de habilitar la campaña.

## Uso en la siguiente etapa

Instalar el paquete editable para registrar `hermes-estudios`, copiar el ejemplo dentro de
`.secretos/`, elegir IDs reales de modelos y establecer las API keys únicamente en el entorno.
La configuración habitual `.env` proporciona el acceso al inventario y a las claves SSH.
Cada host debe tener Docker y Python 3 con soporte de `tarfile` `filter='data'`; Hermes no instala
Docker en el host. La cuenta SSH debe poder usar Docker y escribir en su caché de usuario.
El bloqueo entre campañas y la receta instalada se guardan en `~/.cache/hermes-estudios/`.

```bash
.venv/bin/python -m pip install -e '.[desarrollo]'
cp infraestructura/estudio_32.json.ejemplo .secretos/estudio_32.json
chmod 600 .secretos/estudio_32.json
hermes-estudios catalogo
hermes-estudios planificar .secretos/estudio_32.json
```

`planificar` solo genera archivos locales: no abre SSH, no crea fallos y no llama a modelos.
El plan queda congelado junto al prompt y herramientas. Cambiar configuración/código exige
otro nombre de campaña. Los comandos siguientes quedan para la etapa de pruebas autorizada:

```bash
hermes-estudios preparar-casos .secretos/estudio_32.json --confirmar
hermes-estudios diagnosticar-modelos .secretos/estudio_32.json --confirmar
hermes-estudios preflight .secretos/estudio_32.json
hermes-estudios validar-laboratorio .secretos/estudio_32.json --confirmar
hermes-estudios ejecutar .secretos/estudio_32.json --confirmar
hermes-estudios resumir .secretos/estudios/piloto_32_v1
```

`preparar-casos` (también disponible como `construir`) ejecuta el mismo instalador en cada
VPS. SSH transmite únicamente la receta de texto pequeña; cada VPS descarga Debian y sus
paquetes y construye su imagen localmente. No se usa docker save/load ni se transfieren capas.
Los recursos y configuraciones de los 32 casos están en la imagen; sus manifiestos privados
quedan en `/opt/hermes-estudios/casos/` con estado `preparado_sin_activar`. No se arrancan
servicios ni se inyectan fallos durante la preparación. Los certificados se generan por VPS.
La comparación usa huella de receta, digest de Debian y versiones de paquetes; cada servidor
conserva su propio ID de imagen, que se fija para los ensayos de esa máquina. El catálogo de
causas y los manifiestos quedan fuera del filesystem visible al modelo.
`preflight` comprueba Docker, imagen e inventario de CPU/RAM/disco. `validar-laboratorio` prueba
baseline, inyección, reparación de referencia, evaluador y limpieza por caso y servidor, sin
LLM. La campaña pagada exige una validación completa para la misma imagen y código. Para un
primer piloto reducido se puede seleccionar `casos: ["WEB-01"]`, menos modelos y una repetición,
con otro nombre de campaña; después se prepara el plan completo.

Se guardan `plan.json`, `validacion_laboratorio.json`, un diario JSONL sincronizado por evento
y un resultado JSON por intento, `resultados.csv` y `resumen.json`. Carpetas privadas 0700 y
archivos 0600 dentro de `.secretos/`. Un diario interrumpido sin resultado bloquea su repetición
automática para evitar cargos duplicados. Los resultados terminados se conservan, incluidos
fracasos; una reanudación los omite. No se deben eliminar selectivamente intentos fallidos.

Si un proceso muere de forma abrupta, el operador debe revisar los contenedores con
etiqueta `hermes.estudio=1`, los diarios y `/run/lock/hermes-estudios.lock` antes de otra campaña.
No hay una limpieza global automática que pueda matar ensayos de otro operador. Un bloqueo
obsoleto debe retirarse manualmente solo después de verificar que no hay campaña activa.

La revisión del diagnóstico no modifica el resultado original:

```bash
hermes-estudios anotar-diagnostico .secretos/estudios/piloto_32_v1 ensayo-IDENTIFICADOR \
  --correcto si --revisor investigador1 --justificacion 'Causa y evidencia contrastadas con el caso'
hermes-estudios resumir .secretos/estudios/piloto_32_v1
```

Para reducir sesgo, el revisor debería evaluar textos sin conocer el modelo. Esta versión
registra autoría de la revisión, pero no implementa doble revisión ni cegamiento automático.

## Interpretación

El informe presenta éxito por intento evaluable y sobre todos los intentos, errores técnicos
separados, mediana temporal de éxitos, consumo total y coste por éxito **incluyendo fracasos**.
Las comparaciones pareadas usan solo bloques completos entre cada par de modelos. No se
construye una puntuación arbitraria que mezcle seguridad, velocidad y dinero.

Los intervalos Wilson al 95% son descriptivos: las repeticiones de un mismo caso/servidor no
son independientes. Para inferencia confirmatoria se necesita un análisis por bloques/casos,
un plan de potencia y criterios fijados antes de observar resultados. Se deben informar los
32 casos, las exclusiones técnicas, las versiones exactas, los límites y el número de réplicas.

## Referencias de protocolo

La capa HTTP sigue las interfaces documentadas de [Gemini compatible con OpenAI](https://ai.google.dev/gemini-api/docs/openai),
[Z.AI Chat Completions](https://docs.z.ai/api-reference/llm/chat-completion) y
[DeepSeek Chat Completions](https://api-docs.deepseek.com/api/create-chat-completion/).
La continuidad de metadatos de razonamiento al usar herramientas sigue la guía de
[DeepSeek thinking mode](https://api-docs.deepseek.com/guides/thinking_mode/). Estas referencias
no sustituyen validar la compatibilidad de la versión concreta del modelo en el piloto.

## Supervisión sin intervención

El flujo de Luna como supervisor está definido en [supervision_experimentos.md](supervision_experimentos.md).
La caída se confirma antes del modelo y la evaluación comienza después de su cierre. No hay
monitor HTTP concurrente ni reparaciones del supervisor durante el intento. Los comandos
`estado`, `siguiente` y `ejecutar-caso` permiten observar y ejecutar el plan sin escoger
otro perfil ni repetir resultados fallidos.
