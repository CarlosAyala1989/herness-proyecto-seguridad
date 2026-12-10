# Ejecutar los casos restantes en segundo plano

Desde la raíz del repositorio, las pruebas pendientes se ejecutan sobre esta máquina. Los
casos 1–3 fueron ejecutados antes sobre las VPS; no se incluyen de nuevo.

```bash
./ejecutar-pruebas-restantes
```

El comando inicia un proceso independiente y devuelve el control a la terminal.
Ejecuta los casos 4 al 32, **uno por uno**, con los 12 perfiles seleccionados y tres
repeticiones en el único host local: 36 ensayos por caso, 1044 en total. Cada participante
termina antes de iniciar el siguiente. Los informes llevan `local_` y no deben mezclarse
directamente con los casos 1–3 ejecutados en dos VPS.

Prepara la imagen local una vez antes de iniciar la cola:

```bash
.venv/bin/python -m aplicacion.comandos.estudios construir \
  .secretos/estudios/config_preparacion_local.json --confirmar
```

Este paso descarga Debian y construye la imagen en Docker local. No activa incidentes ni
llama modelos.

Para elegir un único caso pendiente, por número o por ID:

```bash
./ejecutar-pruebas-restantes iniciar --caso 5
# Equivalente: iniciar --caso PRX-01
```

Ese comando ejecuta únicamente los 36 ensayos locales del caso 5 y termina. Puedes ejecutar
cualquier caso configurado de la cola (4 al 32), sin necesidad de terminar los anteriores.
Para ejecutar todos los restantes automáticamente, en secuencia:

```bash
./ejecutar-pruebas-restantes iniciar --todos
```

Omitir `--caso` y `--todos` conserva el comportamiento original: todos los casos de la cola.

La cola local preparada está en `.secretos/estudios/cola_local/cola.json`;
cada entrada apunta a una configuración de un solo caso y su propio plan congelado.
Las configuraciones y los resultados permanecen en `.secretos/estudios/`.
El proceso conserva el usuario, entorno y sesiones de CLI con que se inicia.
Usar el mismo usuario de las pruebas anteriores y mantener las CLI autenticadas.

## Consultar y detener

```bash
./ejecutar-pruebas-restantes estado
# Consultas explícitas, independientemente del último inicio:
./ejecutar-pruebas-restantes estado --caso 5
./ejecutar-pruebas-restantes estado --todos
tail -f .secretos/estudios/cola_local/campana.log
./ejecutar-pruebas-restantes detener
```

`estado` recuerda el alcance del último inicio: si iniciaste un caso, muestra solo ese;
si iniciaste todos, muestra todos. Antes del primer inicio muestra toda la cola.
Informa para cada caso los ensayos planificados, cerrados y pendientes, el conteo de
resultados (éxitos, fracasos, errores, ayudas y esperas agotadas) y diarios sin cierre.
Incluye los totales del alcance consultado; un caso completado puede contener fracasos.
`--caso` y `--todos` permiten consultar otro alcance sin cambiar la ejecución ni lo que
recordará el próximo `estado` sin argumentos. El estado del proceso global se informa
aparte del progreso de los casos consultados.

`estado` consulta solo archivos y el bloqueo local, sin llamar modelos ni servidores.
Muestra caso, fase, posición en la cola y si el proceso continúa activo. El log muestra
cada ensayo cerrado; CSV y resumen se actualizan tras cada ensayo en su directorio.
`detener` solicita terminar después del caso actual, sin interrumpir al participante.
Para continuar, usar de nuevo el comando de inicio: omite resultados ya cerrados,
incluidos los fallidos. Un bloqueo impide iniciar dos copias de esta cola.

## Preparación y criterios de parada

El trabajador usa la CLI de estudios existente. Antes del primer caso pendiente realiza
el diagnóstico de proveedores; lo reutiliza entre casos únicamente si coinciden los
perfiles y la huella del código. Para cada caso valida el laboratorio en ambas VPS
antes de los intentos medidos. Esas comprobaciones técnicas son preparación separada.
Después confirma el fallo antes de cada participante y evalúa al terminar, siguiendo
`sin_intervencion_v1`. No agrega otro modelo supervisor.

La espera por inactividad es de 300 segundos. Hermes no impone topes de tiempo total,
tokens, respuestas, herramientas ni salida en estas configuraciones; siguen aplicando
los límites propios de los proveedores. El consumo de los participantes y del diagnóstico
continúa siendo el habitual; cerrar el chat elimina el consumo de supervisión del chat.

Errores de configuración del participante, fracasos, ayuda y espera agotada quedan
registrados y la CLI continúa según su política. Errores de infraestructura, validación,
diarios sin cierre o cambios del código detienen la cola para revisión. No hay rescate,
reintentos automáticos ni sustitución de modelos. No borrar diarios o bloqueos para
forzar una reanudación. Las huellas existentes nunca se reescriben para saltar controles.

Se puede cerrar el chat y la terminal después del inicio. La máquina local, base de datos,
red y VPS deben seguir encendidas; suspender o reiniciar la máquina interrumpe el trabajo.
No hay arranque automático tras reinicio, y un intento interrumpido necesita revisión.
No editar el código ni ejecutar campañas manuales simultáneas durante la cola.
