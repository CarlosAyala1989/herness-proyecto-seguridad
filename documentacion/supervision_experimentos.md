# Supervisión de experimentos por Luna

Luna es el asistente supervisor elegido por el investigador (por ejemplo, GPT-6 Luna con
esfuerzo Max). Cambiar el modelo del chat no cambia los perfiles participantes de Hermes.
El supervisor ejecuta comandos de control; el modelo participante decide los comandos que
reparan el servicio. El supervisor no pertenece al ranking de participantes.

## Flujo obligatorio

1. El plan congelado asigna caso, servidor, repetición, modelo, esfuerzo y proveedor.
2. Hermes prepara el laboratorio y activa el fallo del caso. Comprueba externamente que
   existe un fallo funcional y que el servicio independiente de control continúa sano.
   Una caída no confirmada termina como error de infraestructura, sin invocar al modelo.
3. Hermes entrega únicamente el síntoma y las herramientas al perfil asignado. Luna espera.
   No hay evaluador HTTP en paralelo, rescates ni instrucciones particulares del supervisor.
4. El participante elige sus diagnósticos, comandos y reparaciones. Hermes valida y ejecuta
   sus acciones y devuelve las salidas reales. Los errores de comandos son observaciones
   para ese mismo participante; Luna no decide cómo resolverlos.
5. Cuando el participante usa `finalizar`, pide ayuda o su ejecución se cierra por error,
   cancelación o inactividad, Hermes empieza la evaluación independiente. No envía ese
   veredicto al participante para darle una segunda oportunidad.
6. El evaluador comprueba funcionalidad, estabilidad y seguridad. Luna revisa esa evidencia;
   no acepta una afirmación de éxito como prueba suficiente. Se registra el resultado y
   después se elimina el contenedor. Una ayuda solicitada no es éxito autónomo.

Durante la fase del participante no se ejecutan sondeos externos. Las comprobaciones de
escritura y base de datos solo ocurren en preparación y evaluación. Por ello el instante
exacto de recuperación durante el trabajo no se mide: `segundos_hasta_recuperacion` queda
nulo. Sí se mide el tiempo del agente y el tiempo hasta completar la verificación final.

Los diarios identifican `fase_preparacion`, `fallo_confirmado`, `fase_agente`,
`agente_terminado`, `fase_evaluacion`, `evaluacion`, `fase_limpieza` y `fin`. Los planes y
resultados incluyen la política `sin_intervencion_v1`.

## Comandos simples del supervisor

El caso 1 es `WEB-01`. Se puede indicar por número o por ID. Estos ejemplos son instrucciones
para la siguiente etapa; escribirlos en esta documentación no activa los casos.

```bash
# Estado local: no SSH, modelos, sondas ni modificación de archivos.
.venv/bin/python -m aplicacion.comandos.estudios estado CONFIG.json --caso 1

# Ejecutar únicamente el siguiente ensayo pendiente que ya asignó el plan.
.venv/bin/python -m aplicacion.comandos.estudios siguiente CONFIG.json --caso 1 --confirmar

# Ejecutar todos los ensayos pendientes de ese caso, en el orden del plan.
.venv/bin/python -m aplicacion.comandos.estudios ejecutar-caso CONFIG.json --caso 1 --confirmar
```

Ninguno de estos comandos ofrece un selector para reemplazar el modelo participante. Los
resultados cerrados se omiten, aunque fueran fallos. Un diario sin resultado impide repetir
silenciosamente un intento posiblemente cobrado. `estado` muestra esos diarios como
`sin_cierre`: no demuestra que un proceso siga vivo. El supervisor debe observar el proceso
que lanzó; nunca tratar un diario interrumpido como permiso para repararlo o repetirlo.

Los comandos de ejecución mantienen los requisitos previos de diagnóstico de modelos y
validación técnica del laboratorio. Cambiar el código invalida las huellas anteriores: no
se deben editar esas huellas para saltar la comprobación. Las verificaciones técnicas se
realizan antes de la campaña y sus resultados no se mezclan con los intentos experimentales.

## Conducta ante errores

- Error de un comando: lo recibe y resuelve el participante si decide hacerlo.
- Respuesta sin herramienta válida: actúa el protocolo fijo de Hermes, sin consejos de Luna.
- Error del proveedor, petición de ayuda o inactividad de diez minutos: cerrar y registrar;
  no cambiar de modelo ni continuar asistiendo ese mismo intento.
- Fallo de infraestructura o de limpieza: detener la campaña y conservar la evidencia.
- Falsa declaración de éxito: registrar el fallo del verificador como falso éxito.

El presupuesto de tiempo total, tokens, respuestas y herramientas continúa sin topes en
el perfil preparado. Los diez minutos corresponden a silencio del proveedor, no a una
obligación de interrumpir un agente que sigue activo.

## Texto para el objetivo del supervisor

> Ejecuta los ensayos pendientes del caso solicitado usando únicamente los comandos de
> supervisión de Hermes y el plan congelado. Confirma la caída antes de lanzar al participante.
> Mientras trabaja, observa el proceso y los registros locales, sin SSH manual, reparaciones,
> diagnósticos adicionales, cambios de código ni sugerencias. Al cerrarse el intento, revisa
> el veredicto independiente posterior y las métricas registradas. No rescates, sustituyas ni
> repitas un participante fallido. Continúa con el siguiente ensayo asignado del mismo caso
> hasta que no queden pendientes; detente ante infraestructura inválida o un diario sin cierre.
> Mantén separados el consumo del supervisor y el del participante. No actives otros casos.

## Verificación de este cambio

Se verifican con laboratorios y modelos simulados: el orden de fases, el bloqueo ante una
caída no confirmada, la ausencia de sondeos y comandos del supervisor durante la IA, el
cierre ante errores sin rescate ni reintento, la selección del siguiente perfil y la lectura
local del estado. Esta validación del flujo no ejecuta incidentes ni llamadas pagadas.

Resultado de la revisión del flujo: **151 pruebas seleccionadas aprobadas**, Ruff sin errores
ni diferencias de formato y preflight de MAYRA y GABRIELA satisfactorio. Se comprobaron también
las rutas completas de `siguiente` y `ejecutar-caso` con transportes, laboratorios y modelos
simulados: perfil/servidor asignados, un solo ensayo cuando corresponde y omisión de fallos
ya cerrados. No se iniciaron casos ni se hicieron llamadas pagadas en esta revisión.

La nueva huella del flujo deja obsoletos los diagnósticos anteriores de la campaña preparada.
El estado local muestra esa condición y la falta de validación dinámica vigente; el programa
bloquea un inicio prematuro. Antes del primer intento de la siguiente etapa se repetirán el
diagnóstico de conexión y la validación técnica correspondiente, fuera del intento medido.
La evidencia de esta revisión está en `.secretos/estudios/web01_sin_topes_v10/revision_supervision.json`.
