[Nombres y orden de autoría por confirmar]

Universidad Privada de Tacna

[Escuela profesional, correos institucionales y ORCID, si corresponde]

# Resumen

La administración remota asistida por inteligencia artificial permite ejecutar tareas sobre servidores, pero el fallo del agente puede interrumpir una operación y dejar incierto el estado de la infraestructura. Este estudio plantea evaluar la continuidad de las tareas en Hermes mediante una política que asigna la operación a una IA alternativa y, cuando se requiere intervención humana, notifica al administrador. Se propone un diseño comparativo por bloques en servicios Linux, con fallos controlados del agente inicial, estados de partida reproducibles y verificación independiente de la tarea. Los indicadores principales son la finalización verificada tras el relevo, el tiempo hasta la verificación, la entrega de avisos y la proporción de fallos sin atención comprobada. La evidencia funcional disponible documenta operaciones remotas en dos servidores Linux y el uso de tres proveedores de IA. La evaluación integral del relevo y del escalamiento humano permanece pendiente de registros experimentales. La contribución consiste en definir un protocolo que permite seguir cada tarea desde la interrupción del agente hasta un estado verificable. El alcance se limita a las configuraciones, servicios y condiciones del entorno evaluado.

*Palabras clave:* resiliencia agéntica, administración remota, infraestructura TIC, relevo entre agentes, escalamiento humano

# 1. Introducción

La administración remota de infraestructura de tecnologías de la información y la comunicación (TIC) comprende tareas de diagnóstico, mantenimiento y recuperación que pueden iniciarse desde distintos canales. Leite et al. (2019) sistematizan los conceptos y desafíos de DevOps, mientras que X. Zhang et al. (2025) examinan sus variantes y las relaciones entre ellas. Shahin et al. (2017) revisan las prácticas de integración, entrega y despliegue continuos. O’Connor et al. (2017) abordan la ingeniería continua desde la arquitectura de microservicios, y Balalaie et al. (2016) documentan su adopción en una migración a una arquitectura nativa de la nube. En el ámbito de ChatOps, S.-K. Wang et al. (2024) incorporan modelos de lenguaje para interpretar solicitudes de operación sobre microservicios, mientras que Lai et al. (2025) aplican la interacción conversacional a la configuración y supervisión de despliegues.

El problema aparece cuando el agente falla después de aceptar una tarea. En una consulta, la consecuencia puede ser la ausencia de respuesta. En una operación que modifica el servidor, puede quedar un cambio aplicado sin confirmación, una acción parcialmente ejecutada o una tarea que requiere intervención humana. Repetir la instrucción sin comprobar el estado actual puede duplicar operaciones o agravar la interrupción. La resiliencia digital exige considerar la recuperación y el seguimiento de las operaciones afectadas (Adel et al., 2025; Bonilla et al., 2026). La continuidad operativa se ha estudiado también en servidores afectados por fallos de hardware en plataformas en la nube (Lyu et al., 2023) y ante fallos que degradan el servicio de forma lenta en sistemas distribuidos (Lu et al., 2025).

En este estudio, la resiliencia agéntica se define operativamente como la capacidad del flujo de administración para conservar el seguimiento de una tarea después del fallo de la IA inicial, transferir su atención a una IA alternativa cuando procede y notificar al administrador cuando la continuación automatizada requiere intervención humana. La recuperación de un servicio y la continuidad del agente son fenómenos distintos. Un servicio puede seguir disponible aunque el agente falle, y un agente puede responder sin haber recuperado el servicio.

La pregunta principal es la siguiente. ¿En qué medida el relevo entre agentes de IA y el aviso al administrador permiten dar continuidad a las tareas de administración remota de infraestructura TIC tras el fallo del agente inicial? El objetivo general es evaluar esa continuidad. Los objetivos específicos son estimar la proporción de tareas completadas y verificadas por la IA de respaldo, medir el tiempo hasta su finalización, evaluar la entrega y oportunidad de los avisos y cuantificar los fallos cuya atención queda sin comprobar.

# 2. Trabajos relacionados o estado del arte

## 2.1. ChatOps y operación remota

Leite et al. (2019) relacionan los conceptos de DevOps con las herramientas de automatización, y X. Zhang et al. (2025) examinan cómo sus variantes responden a distintas necesidades de operación. Shahin et al. (2017) sistematizan las prácticas de integración, entrega y despliegue continuos. O’Connor et al. (2017) analizan esas prácticas desde la arquitectura de microservicios, mientras que Balalaie et al. (2016) documentan su aplicación en una migración incremental a una arquitectura nativa de la nube. Estos trabajos sitúan la automatización remota dentro de los procesos de desarrollo y operación.

La mensajería permite concentrar consultas y tareas administrativas en un canal accesible para el operador. Rohmawati et al. (2023) presentan un bot de WhatsApp para monitorear recursos de servidores, e Idhom et al. (2018) aplican Telegram al monitoreo remoto de Linux. En otro entorno, Mulyana et al. (2018) emplean un bot para organizar tareas administrativas de un curso. Iparraguirre-Villanueva et al. (2023) revisan el uso de bots conversacionales en la gestión de incidentes. En conjunto, estos antecedentes muestran cómo el chat puede servir de punto de acceso a tareas operativas y de coordinación.

En microservicios, S.-K. Wang et al. (2023) integran monitoreo, pruebas y alertas mediante la composición de servicios de bajo código. Su trabajo posterior incorpora modelos de lenguaje para interpretar solicitudes dentro de ChatOps4Msa (S.-K. Wang et al., 2024). Lai et al. (2025) aplican la interacción conversacional a la configuración y supervisión de flujos de despliegue. Mosquera et al. (2026) identifican requisitos para asistir la recopilación y evaluación de evidencia en la etapa de *staging*, mientras que Assante et al. (2026) documentan requisitos de autenticación, extensibilidad e integración al desplegar agentes conversacionales.

Para delimitar qué funciones puede asumir un bot, Santhanam et al. (2022) clasifican sus usos en ingeniería de software, y Savary-Leblanc et al. (2023) organizan las capacidades de los asistentes de software. Lebeuf et al. (2018) describen su función como apoyo a usuarios y equipos, y Lebeuf et al. (2019) proponen una taxonomía que distingue sus funciones y formas de interacción. Lambiase et al. (2025) reúnen motivaciones, beneficios y dificultades de adopción. Storey et al. (2019) recogen las preguntas de investigación y los desafíos discutidos en el seminario Dagstuhl.

La coordinación mediante bots depende de la tarea y del equipo que los utiliza. Storey y Zagalsky (2016) plantean estudiar sus efectos sobre la productividad. Hukal et al. (2019) examinan cómo los bots coordinan actividades en proyectos abiertos, y Wessel et al. (2018) caracterizan sus funciones en esos proyectos. Laitinen et al. (2021) estudian la interacción de equipos con un bot programable en Slack, mientras que Peng y Ma (2019) analizan el uso de un bot de recomendación de revisores mediante menciones en GitHub. Para la administración remota, queda por evaluar cómo se sigue una tarea tras el fallo del agente hasta acreditar su finalización o la entrega del aviso al administrador.

## 2.2. AIOps, diagnóstico y autorremediación

Diaz-de-Arcaya et al. (2023) examinan los desafíos y las oportunidades de incorporar MLOps y AIOps en organizaciones. L. Zhang et al. (2025) distinguen tareas, fuentes de datos y métodos de evaluación de los modelos de lenguaje aplicados a operaciones. De la Cruz Cabello et al. (2025) se concentran en la detección de anomalías en registros, mientras que Yu et al. (2024) estudian cómo un asistente facilita el análisis de anomalías en el monitoreo de servicios. Jiang et al. (2024) recomiendan consultas para investigar incidentes, y Goel et al. (2024) incorporan datos de distintas etapas del ciclo de vida del software para apoyar su gestión.

El análisis de causa raíz requiere relacionar los síntomas con sus posibles orígenes. Y. Chen et al. (2024) utilizan modelos de lenguaje y datos de diagnóstico en RCACopilot, y Dogga et al. (2023) proponen una taxonomía y herramientas para etiquetar causas en informes de incidentes. Żurkowski y Zieliński (2024) adaptan el análisis a aplicaciones nativas de la nube. Duan et al. (2025) combinan registros, métricas y trazas, mientras que R. Ding et al. (2023) estudian el diagnóstico interpretable basado en trazas a gran escala. Pham et al. (2025) aportan casos y métodos de referencia para comparar el desempeño de los métodos de diagnóstico.

S. Zhang et al. (2025) organizan los métodos de diagnóstico de fallos en microservicios, y Barata et al. (2026) revisan tanto la detección de anomalías como la identificación de causa raíz. Entre los métodos específicos, J. Yang et al. (2024) incorporan información sobre las operaciones de los microservicios, y Li et al. (2025) aplican autoencoders al análisis de trazas. J. Chen et al. (2024) emplean representaciones mediante grafos para clasificar fallos, mientras que P. Zhang et al. (2026) combinan topología y datos multimodales. Estas diferencias permiten precisar si el resultado evaluado es la detección de una anomalía o la localización de su causa.

Los sistemas agénticos también permiten estudiar cómo se fundamenta una conclusión diagnóstica. Joshi et al. (2026) proponen un método basado en evidencia trazable y calibrada. Lyu et al. (2026) transforman la telemetría operativa en representaciones visuales para diagnosticar incidentes en producción. Y. Yang et al. (2026) centran su análisis en los incidentes experimentados por usuarios de cargas de inteligencia artificial en la nube. Estos trabajos aportan criterios para determinar qué información diagnóstica puede corroborarse antes de utilizarla para orientar una intervención.

La autorremediación añade una acción sobre el entorno. Sarda et al. (2024) evalúan playbooks generados y ejecutados con ayuda de modelos de lenguaje. Z. Yang et al. (2026) estudian la reconciliación de cambios con la configuración declarativa, y Diaz-de-Arcaya et al. (2024) exploran parches de infraestructura como código con modelos restringidos. Pattnayak (2026) verifica la factibilidad de planes bajo restricciones operativas. Bonilla et al. (2026) sitúan la autorrecuperación en el continuo entre el borde y la nube. Cuando falla el agente que debía intervenir, queda por comprobar si la tarea se sigue hasta una finalización verificada o hasta la entrega de un aviso al administrador.

## 2.3. Relevo, enrutamiento y supervisión humana

El enrutamiento aporta criterios para elegir el modelo que recibe una solicitud. Feng et al. (2025) condicionan esa selección a preferencias de calidad y coste, mientras que Panda et al. (2025) estudian la selección adaptativa bajo restricciones presupuestarias. X. Wang et al. (2025) proponen enrutamiento dinámico entre modelos, y D. Ding et al. (2025) combinan la selección del modelo con la asignación de cómputo durante la inferencia. Para el protocolo de Hermes, la elección de un respaldo debe considerar además qué acciones de la tarea interrumpida se ejecutaron y cuáles siguen pendientes.

Fu et al. (2026) distribuyen subtareas de diagnóstico entre agentes especializados, lo que aporta un antecedente de coordinación. La comunicación con el administrador plantea requisitos propios de interacción. Allouch et al. (2021) revisan tecnologías y desafíos de los agentes conversacionales, y Mohamad Suhaili et al. (2021) sintetizan problemas de diseño de chatbots de servicio. Ouaddi et al. (2024) describen arquitecturas, herramientas y lenguajes específicos del dominio para construir agentes conversacionales. Estos trabajos orientan el diseño de la interfaz mediante la que el operador recibe el estado de la tarea.

Mariani et al. (2023) organizan líneas de investigación sobre agentes conversacionales con IA, mientras que Ling et al. (2021) identifican factores que influyen en su adopción y uso. Borsci et al. (2022) proponen una escala para medir la usabilidad de la interacción, y Lewandowski et al. (2023) plantean evaluar el funcionamiento de estos agentes de forma continua y desde varias perspectivas. En el protocolo, el aviso debe identificar la tarea, el estado confirmado y la acción pendiente. El seguimiento tras el fallo debe continuar hasta que se verifique la finalización o se documente la entrega del aviso.

## 2.4. Verificación y brecha del estudio

La reproducibilidad de una prueba de resiliencia depende de especificar el fallo y las condiciones en las que se introduce. Botros et al. (2024) plantean experimentación adaptativa para evaluar la antifragilidad en sistemas de nube, mientras que Zheng et al. (2026) exploran combinaciones acotadas de fallos para orientar el diagnóstico. Lu et al. (2025) examinan escenarios de degradación lenta en sistemas distribuidos. Adel et al. (2025) comparan interrupciones de infraestructura TIC y estrategias de recuperación, y Lyu et al. (2023) estudian la continuidad operativa de servidores afectados por fallos de hardware. Estos antecedentes ayudan a definir por separado el fallo del agente y la condición del servicio administrado.

La verificación del estado final depende de la propiedad que se evalúa. Xiong et al. (2024) aplican validación proactiva para detectar degradaciones en infraestructura de IA, y Sun et al. (2024) verifican la vivacidad de la reconciliación en controladores de clúster. Boluda-Prieto et al. (2026) estudian mecanismos de autorrecuperación para la continuidad de datos industriales, mientras que Somashekar et al. (2024) evalúan el ajuste operativo de configuraciones después del despliegue. Zita y Malkawi (2026) proponen una arquitectura adaptable mediante políticas aprendidas, y Z. Wang et al. (2024) diagnostican anomalías de red que afectan aplicaciones en nubes de producción.

Las comprobaciones pueden cubrir tanto el comportamiento del servicio como las propiedades de su interfaz. Atlidakis et al. (2019) presentan RESTler, que prueba API REST mediante secuencias de solicitudes con estado. Atlidakis et al. (2020) formulan propiedades de seguridad comprobables para API de servicios en la nube. En las interfaces conversacionales, Hasal et al. (2021) examinan la privacidad y la protección de datos, J. Yang et al. (2023) sistematizan amenazas y medidas de protección, y Sebastian (2023) estudia estrategias para proteger la información que los usuarios comparten con asistentes de IA.

Pasquini et al. (2026) muestran que la manipulación de telemetría puede influir en las decisiones operativas de agentes de AIOps. En el protocolo de Hermes, esta observación motiva una comprobación independiente del estado del servicio y un registro de la entrega del aviso cuando se necesita intervención humana. El resultado de la tarea se establece mediante evidencia funcional, y la entrega del aviso se acredita mediante el registro disponible del canal. La brecha específica es el seguimiento de la misma tarea tras el fallo del agente inicial hasta verificar su finalización o acreditar que el aviso llegó al administrador.

# 3. Metodología

## 3.1. Diseño del estudio y preguntas operativas

Se plantea un estudio aplicado con comparación experimental por bloques. La unidad de análisis es un intento de tarea administrativa sobre un servidor bajo una condición de fallo predefinida del agente inicial. Cada bloque reúne la misma tarea, servidor, condición inicial, fallo y repetición. En cada bloque se propone contrastar el flujo con IA de respaldo y aviso al administrador frente al flujo de un único agente con aviso al administrador, usando el mismo criterio de verificación y plazo de seguimiento. Este comparador es una decisión del protocolo propuesto y su adopción debe constar en la versión ejecutada. Las preguntas operativas abarcan cuántas tareas recupera el relevo, cuánto tarda, cuántos avisos se entregan y cuántos fallos quedan sin atención comprobada.

## 3.2. Plataforma Hermes y flujo de recuperación agéntica

Hermes proporciona interfaces de operación manual y asistida por IA, un backend de administración, inventario de servidores, autorización por operación y registros de auditoría. Utiliza conexiones remotas por SSH y canales de mensajería para funciones administrativas o de alerta. El flujo objeto de evaluación requiere registrar la interrupción del agente inicial, verificar qué cambios llegaron a aplicarse y entregar a la IA alternativa la identificación de la tarea, las acciones confirmadas, el estado actual y las restricciones vigentes. El cierre exige una comprobación externa. Cuando el relevo no es viable o no produce un resultado verificable, el flujo genera un aviso con el problema observado, el estado de la operación y las acciones pendientes. La implementación observada permite fundamentar las capacidades de base de Hermes. El relevo y el aviso específico se describen como mecanismo bajo evaluación, pendiente de evidencia de extremo a extremo.

## 3.3. Infraestructura y servidores utilizados

La evidencia funcional disponible corresponde a dos VPS Linux. Para la campaña de resiliencia se plantea utilizar servicios Linux en entornos aislados, con el mismo estado inicial por bloque y recursos temporales identificables. La ficha de ejecución debe preservar el identificador anonimizado del servidor, distribución y versión, versión de Hermes, servicio intervenido y condiciones de carga que puedan afectar el tiempo. Las conclusiones se limitarán a la infraestructura efectivamente registrada.

## 3.4. Catálogo de incidentes

El diseño de Hermes contiene 32 incidentes de servicios que pueden utilizarse para seleccionar tareas de laboratorio (Hermes, 2026a). La evaluación propuesta requiere registrar también el fallo del agente como una dimensión experimental propia. Se consideran, como escenarios candidatos, la indisponibilidad del proveedor antes de actuar, la interrupción durante una tarea, la salida inválida y la ausencia de una respuesta dentro del plazo. La selección debe indicar en qué punto se introduce cada fallo, qué efectos pueden persistir y qué evidencia permite distinguir una operación exitosa de una ejecución incompleta. La confirmación del estado inicial y el uso de criterios verificables recogen principios de los estudios de pruebas de resiliencia y evaluación reproducible (Pham et al., 2025; Zheng et al., 2026).

## 3.5. Modelos y configuraciones

La validación funcional previa documenta el uso de Codex, Antigravity y Kiro en dos VPS. Para la comparación de resiliencia, cada perfil exige registrar proveedor, modelo, versión disponible, configuración de inferencia, vía de ejecución, permisos y límites temporales. Se identifica por separado el perfil inicial y el perfil de respaldo. Cuando cambian conjuntamente el modelo y el cliente o proveedor, la unidad comparada es la configuración operativa completa. El plan previo de 15 configuraciones, dos VPS y tres repeticiones para 32 incidentes pertenece al diseño de recuperación autónoma ya documentado en Hermes. El tamaño efectivo del nuevo estudio se determinará con el diseño aprobado y los intentos registrados.

## 3.6. Variables y métricas

**Tabla 1**

*Indicadores del estudio de resiliencia agéntica*

| Indicador | Definición operacional |
| - | - |
| Finalización tras el relevo | Tareas completadas por la IA alternativa y verificadas, divididas entre los fallos iniciales evaluables asignados al flujo con relevo. |
| Tiempo de finalización | Segundos entre el registro del fallo inicial y la comprobación independiente satisfactoria. |
| Entrega de avisos | Avisos entregados con evidencia verificable, divididos entre las tareas clasificadas como casos de escalamiento. |
| Tiempo de aviso | Segundos entre la decisión de escalar y la evidencia de entrega. Se registra además el tiempo total desde el fallo inicial. |
| Fallos sin atención comprobada | Fallos iniciales sin finalización verificada ni aviso de intervención entregado al cierre, divididos entre los fallos iniciales evaluables. |
| Consumo de recursos | Uso por agente en su unidad original, coste cuando se dispone de tarifa y medición suficiente, y operaciones ejecutadas. |

*Nota.* La entrega técnica del aviso, su lectura y la resolución manual son eventos diferentes. El indicador de atención debe conservar el estado de cada uno cuando exista evidencia.

## 3.7. Procedimiento experimental

El ensayo comienza con la identificación de la tarea y la verificación del estado inicial del entorno. La IA inicial recibe el mismo contexto para las ejecuciones comparables. Se introduce el fallo en el punto previsto y se registra su momento con una referencia temporal consistente. El controlador conserva el resultado de las operaciones ya ejecutadas y aplica el flujo asignado al bloque. Al terminar, se comprueba independientemente el resultado de la tarea o se registra el escalamiento. El entorno debe volver a su estado inicial antes de la siguiente repetición. El orden de ejecución se debe fijar o contrabalancear para reducir el efecto de cambios de carga, cuotas y disponibilidad. Los errores técnicos, cancelaciones y datos incompletos conservan un estado explícito en el registro.

## 3.8. Verificación de resultados y plan de análisis

La verificación se ajusta a la tarea. Una consulta requiere evidencia concordante con el estado observado, mientras que un cambio exige corroborar el estado final y las restricciones aplicables. Si la tarea afecta la disponibilidad de un servicio, se comprueba su respuesta funcional durante una ventana definida antes de ejecutar. Para los avisos se conserva la evidencia temporal del envío y la confirmación técnica disponible. Cuando solo existe constancia de aceptación por parte del proveedor de mensajería, se informa como envío aceptado. El análisis presentará frecuencias, denominadores, medianas y dispersión. Las comparaciones entre configuraciones se apoyarán en bloques completos y mostrarán por separado las interrupciones atribuibles a infraestructura o configuración.

## 3.9. Procedencia de datos, software y aspectos éticos

Los registros previstos incluyen identificador de la tarea, configuración inicial y alternativa, marcas de tiempo, condición de fallo, veredicto independiente y estado de notificación. El corpus de literatura comprende 80 documentos retenidos tras el descarte inicial, y las 80 obras se citan en el texto. Se utilizó una síntesis temática del conjunto. Para compartir evidencias se prevé retirar credenciales e identificadores de infraestructura y limitar el acceso a trazas operativas. El protocolo contempla tareas en laboratorio. La incorporación de tiempos o conductas de operadores requerirá documentar el procedimiento institucional aplicable y la gestión de esos datos.

# 4. Resultados

## 4.1. Muestra y validación

La validación funcional de Hermes (2026c) documenta 32 comprobaciones reales aprobadas y 386 pruebas unitarias aprobadas. Las comprobaciones reales abarcaron dos VPS Linux y operaciones con tres proveedores de IA, con contraste independiente de acciones de consulta y creación de recursos temporales. Esta evidencia acredita capacidades de administración remota y ejecución asistida requeridas como base del estudio. Los registros disponibles carecen del seguimiento por intento necesario para calcular la muestra evaluable de relevo y escalamiento.

## 4.2. Recuperaciones exitosas y fallidas

La tasa de tareas completadas por una IA de respaldo, la frecuencia de escalamiento y el porcentaje de fallos sin atención comprobada están pendientes de medición en la campaña específica. Para estimarlos se requiere un registro vinculado de fallo inicial, intento de relevo, veredicto funcional y entrega del aviso cuando corresponda. Un resultado inconcluso debe conservarse en su categoría hasta que exista evidencia suficiente para cerrarlo.

## 4.3. Comparación entre modelos y tiempo de recuperación

Los ensayos funcionales documentan que los tres proveedores probados pudieron ejecutar tareas remotas de alcance acotado. Una comparación de resiliencia exige ensayos emparejados que identifiquen el perfil inicial y el de respaldo, el mismo caso y las marcas temporales correspondientes. Por ello, todavía no se estiman diferencias entre configuraciones ni tiempos de finalización o escalamiento.

## 4.4. Uso de recursos y resultados por tipo de incidente y servidor

Las verificaciones de preparación documentan unidades de consumo distintas, como tokens y créditos del proveedor (Hermes, 2026b). La comparación debe conservar cada unidad y contabilizar ambos agentes por tarea. Los resultados por incidente y servidor quedarán disponibles cuando se ejecuten los bloques correspondientes y se vinculen sus registros a la evidencia de verificación.

# 5. Discusión

## 5.1. Hallazgos y contraste con antecedentes

Sarda et al. (2024) evalúan la generación y ejecución de playbooks de Ansible mediante modelos de lenguaje para la autorremediación de microservicios. Pattnayak (2026) verifica si los planes de remediación propuestos cumplen restricciones operativas explícitas. Panda et al. (2025) estudian la selección adaptativa de modelos bajo restricciones presupuestarias. En Hermes, el protocolo exige comprobar qué cambios se aplicaron antes del fallo, conservar el contexto necesario para transferir la tarea y seguirla hasta acreditar su finalización o la entrega de un aviso al administrador.

## 5.2. Implicaciones prácticas

Una política de relevo resulta operativamente útil si el sistema puede recuperar el contexto mínimo de la tarea, comprobar el estado del servidor y decidir si continuar es apropiado. Cuando una operación anterior dejó efectos inciertos, la verificación previa a la continuación reduce la posibilidad de repetir cambios. La calidad del aviso depende de que identifique la tarea, el estado confirmado y la acción pendiente. La entrega del aviso permite evaluar la continuidad de la atención. La recuperación manual se acredita mediante un registro posterior de la intervención.

## 5.3. Amenazas a la validez, limitaciones y trabajo futuro

La validez interna depende de controlar la carga de los servidores, la disponibilidad de proveedores y el momento de inducción del fallo. La validez de constructo depende de distinguir respuesta del modelo, finalización verificada, aviso y resolución humana. La validez externa se limita a los servidores, tareas y fallos incluidos. La evidencia documental actual confirma componentes de base y deja pendiente el ensayo integral del relevo. La siguiente fase del estudio deberá reproducir los bloques aprobados, registrar intentos incompletos y comparar tanto la continuidad conseguida como el tiempo y los recursos adicionales que exige.

# 6. Conclusiones

La resiliencia agéntica en la administración remota de infraestructura TIC puede evaluarse siguiendo el estado de cada tarea después del fallo del agente inicial. La propuesta establece dos vías observables de continuidad. La primera es la finalización verificada mediante una IA alternativa. La segunda es el escalamiento con aviso verificable al administrador. La validación funcional disponible demuestra capacidades de base de Hermes para administración por SSH y asistencia mediante distintos proveedores. La efectividad del relevo, la oportunidad de las notificaciones y la proporción de fallos sin atención comprobada quedan sujetas a los registros de la campaña específica. El protocolo formulado define cómo obtener esa evidencia sin confundir la respuesta del agente con la recuperación efectiva del servicio.

# 7. Contribución de los autores

La asignación del proyecto atribuye a la Persona 1 la investigación bibliográfica, la formulación del problema y los objetivos, y la redacción e integración del informe. La Persona 3 aporta el diseño metodológico y la documentación del procedimiento ejecutado. La declaración nominal de contribuciones se completará con la identificación y el aporte efectivo de cada autor antes de la presentación.

# 8. Disponibilidad de datos y código

El código y la documentación técnica de Hermes están disponibles en el repositorio del proyecto. La disponibilidad de los registros por intento para el estudio específico de relevo y notificación está pendiente de confirmación. La publicación de datos deberá indicar la versión del código, el periodo de obtención y las condiciones de acceso a los registros anonimizados.

# 9. Declaración de conflictos de interés

La declaración individual de los autores queda pendiente de confirmación antes de la presentación.

# 10. Declaración del uso de IA

Se utilizó IA generativa como apoyo para estructurar el manuscrito, sintetizar la literatura y preparar la redacción. La revisión de citas, la validación de la evidencia y la aprobación del contenido corresponden a los autores. El uso de IA como objeto del estudio se documentará por configuración y por intento experimental.

# 11. Financiamiento

La fuente de financiamiento y las contribuciones en especie, si corresponden, quedan pendientes de confirmación por el equipo autor.

# 12. Referencias

Adel, A., Alani, N. H. S., Jan, T., & Prasad, M. (2025). A review of major ICT failures and recovery strategies: Strengthening digital resilience. *Computers & Security, 159*, Article 104678. [https://doi.org/10.1016/j.cose.2025.104678](https://doi.org/10.1016/j.cose.2025.104678)

Allouch, M., Azaria, A., & Azoulay, R. (2021). Conversational agents: Goals, technologies, vision and challenges. *Sensors, 21*, artículo 8448. [https://doi.org/10.3390/s21248448](https://doi.org/10.3390/s21248448)

Assante, M., Candela, L., Dell’Amico, A., Frosini, L., Mangiacrapa, F., Oliviero, A., Pagano, P., Panichi, G., Peccerillo, B., Piccioli, T., & Procaccini, M. (2026). Deploying conversational agents in virtual research environments: Approaches and lessons learned. *SN Computer Science, 7*, artículo 339. [https://doi.org/10.1007/s42979-026-04863-3](https://doi.org/10.1007/s42979-026-04863-3)

Atlidakis, V., Godefroid, P., & Polishchuk, M. (2019). RESTler: Stateful REST API fuzzing. In *2019 IEEE/ACM 41st International Conference on Software Engineering (ICSE)*. [https://doi.org/10.1109/ICSE.2019.00083](https://doi.org/10.1109/ICSE.2019.00083) [VERIFICAR] DOI y paginación editorial.

Atlidakis, V., Godefroid, P., & Polishchuk, M. (2020). Checking security properties of cloud service REST APIs. In *2020 IEEE 13th International Conference on Software Testing, Validation and Verification (ICST)*. [https://doi.org/10.1109/ICST46399.2020.00018](https://doi.org/10.1109/ICST46399.2020.00018) [VERIFICAR] año, congreso, DOI y paginación editorial.

Balalaie, A., Heydarnoori, A., & Jamshidi, P. (2016). Microservices architecture enables DevOps migration to a cloud-native architecture. *IEEE Software, 33*(3), 42–52. [https://doi.org/10.1109/MS.2016.64](https://doi.org/10.1109/MS.2016.64) [VERIFICAR] volumen, número, paginación editorial y DOI; la copia presenta folios 2–12.

Barata, L. M., Sequeira, S., Lopes, E., Inácio, P. R. M., & Freire, M. M. (2026). Anomaly detection and root-cause identification in microservices: A survey. *Cluster Computing, 29*, artículo 309. [https://doi.org/10.1007/s10586-026-06095-9](https://doi.org/10.1007/s10586-026-06095-9)

Boluda-Prieto, M., Mateo-Casali, M. A., Fraile, F., & Alarcon, F. (2026). Resilient edge-to-cloud architecture with self-healing and self-correcting mechanisms for industrial data continuity. *Computers & Industrial Engineering, 213*, artículo 111795. [https://doi.org/10.1016/j.cie.2025.111795](https://doi.org/10.1016/j.cie.2025.111795)

Bonilla, L., Diaz-de-Arcaya, J., Aguirre-Usandizaga, J., & Almeida, A. (2026). AI-driven self-healing across the edge–cloud continuum: A systematic literature review. *Information and Software Technology, 198*, Article 108232. [https://doi.org/10.1016/j.infsof.2026.108232](https://doi.org/10.1016/j.infsof.2026.108232)

Borsci, S., Malizia, A., Schmettow, M., van der Velde, F., Tariverdiyeva, G., Balaji, D., & Chamberlain, A. (2022). The chatbot usability scale: The design and pilot of a usability scale for interaction with AI-based conversational agents. *Personal and Ubiquitous Computing, 26*, 95–119. [https://doi.org/10.1007/s00779-021-01582-9](https://doi.org/10.1007/s00779-021-01582-9)

Botros, J. S., Al-Qora’n, L. F., & Ahmad, A. A.-S. (2024). Towards antifragility of cloud systems: An adaptive chaos driven framework. *Information and Software Technology, 174*, Article 107519. [https://doi.org/10.1016/j.infsof.2024.107519](https://doi.org/10.1016/j.infsof.2024.107519)

Chen, J., Zhang, R., Chen, P., Ren, J., Wu, Z., Wang, Y., Li, X., & Xiong, L. (2024). MTG_CD: Multi-scale learnable transformation graph for fault classification and diagnosis in microservices. *Journal of Cloud Computing: Advances, Systems and Applications, 13*, artículo 103. [https://doi.org/10.1186/s13677-024-00666-0](https://doi.org/10.1186/s13677-024-00666-0)

Chen, Y., Xie, H., Ma, M., Kang, Y., Gao, X., Shi, L., Cao, Y., Gao, X., Fan, H., Wen, M., Zeng, J., Ghosh, S., Zhang, X., Zhang, C., Lin, Q., Rajmohan, S., Zhang, D., & Xu, T. (2024). Automatic root cause analysis via large language models for cloud incidents. In *EuroSys ’24* (pp. 674–688). [https://doi.org/10.1145/3627703.3629553](https://doi.org/10.1145/3627703.3629553)

De la Cruz Cabello, M., Sales, T. P., & Machado, M. R. (2025). AIOps for log anomaly detection in the era of LLMs: A systematic literature review. *Intelligent Systems with Applications, 28*, artículo 200608. [https://doi.org/10.1016/j.iswa.2025.200608](https://doi.org/10.1016/j.iswa.2025.200608)

Diaz-de-Arcaya, J., López-de-Armentia, J., Zárate, G., & Torre-Bastida, A. I. (2024). Towards the self-healing of infrastructure as code projects using constrained LLM technologies. In *2024 ACM/IEEE International Workshop on Automated Program Repair (APR ’24)* (pp. 22–25). [https://doi.org/10.1145/3643788.3648014](https://doi.org/10.1145/3643788.3648014)

Diaz-de-Arcaya, J., Torre-Bastida, A. I., Zárate, G., Miñón, R., & Almeida, A. (2023). A joint study of the challenges, opportunities, and roadmap of MLOps and AIOps: A systematic survey. *ACM Computing Surveys, 56*(4), Article 84. [https://doi.org/10.1145/3625289](https://doi.org/10.1145/3625289)

Ding, D., Mallick, A., Zhang, S., Wang, C., Madrigal, D., Hipolito Garcia, M. D. C., Xia, M., Lakshmanan, L. V. S., Wu, Q., & Rühle, V. (2025). BEST-Route: Adaptive LLM routing with test-time optimal compute. In *42nd International Conference on Machine Learning*. PMLR, vol. 267. [https://icml.cc/virtual/2025/poster/43788](https://icml.cc/virtual/2025/poster/43788) [VERIFICAR] URL y paginación editorial.

Ding, R., Zhang, C., Wang, L., Xu, Y., Ma, M., Wu, X., Zhang, M., Chen, Q., Gao, X., Gao, X., Fan, H., Rajmohan, S., Lin, Q., & Zhang, D. (2023). TraceDiag: Adaptive, interpretable, and efficient root cause analysis on large-scale microservice systems. In *31st ACM Joint European Software Engineering Conference and Symposium on the Foundations of Software Engineering (ESEC/FSE ’23)* (pp. 1762–1773). [https://doi.org/10.1145/3611643.3613864](https://doi.org/10.1145/3611643.3613864)

Dogga, P., Bansal, C., Costleigh, R., Jayagopal, G., Nath, S., & Zhang, X. (2023). AutoARTS: Taxonomy, insights and tools for root cause labelling of incidents in Microsoft Azure. In *2023 USENIX Annual Technical Conference* (pp. 359–372). [https://www.usenix.org/conference/atc23/presentation/dogga](https://www.usenix.org/conference/atc23/presentation/dogga)

Duan, C., Yang, Y., Jia, T., Liu, G., Liu, J., Zhang, H., Zhou, Q., Li, Y., & Huang, G. (2025). FAMOS: Fault diagnosis for microservice systems through effective multi-modal data fusion. In *2025 IEEE/ACM 47th International Conference on Software Engineering (ICSE)* (pp. 2613–2624). [https://doi.org/10.1109/ICSE55347.2025.00073](https://doi.org/10.1109/ICSE55347.2025.00073)

Feng, A., Srinivasan, B., Zhou, Y., Xu, Z., Zhou, K., Guan, S., Chen, Y., Wu, X., Kulkarni, N., Zhang, Y., Shen, Z., Bespalov, D., Mishra, S. S., Teng, Y., Wang, D. Y.-B., Ding, H., & Cheong, L. L. (2025). IPR: Intelligent prompt routing with user-controlled quality-cost trade-offs. In *Proceedings of the 2025 Conference on Empirical Methods in Natural Language Processing: Industry Track* (pp. 2484–2498). Association for Computational Linguistics. [https://doi.org/10.18653/v1/2025.emnlp-industry.170](https://doi.org/10.18653/v1/2025.emnlp-industry.170) [VERIFICAR] DOI.

Fu, F., Ding, H., Qin, Y., Yu, J., & Xu, D. (2026). Leveraging multi-agent framework for root cause analysis. *Complex & Intelligent Systems, 12*, Article 4. [https://doi.org/10.1007/s40747-025-02096-0](https://doi.org/10.1007/s40747-025-02096-0)

Goel, D., Husain, F., Singh, A., Ghosh, S., Parayil, A., Bansal, C., Zhang, X., & Rajmohan, S. (2024). X-lifecycle learning for cloud incident management using LLMs. In *Companion Proceedings of the 32nd ACM International Conference on the Foundations of Software Engineering* (pp. 417–428). [https://doi.org/10.1145/3663529.3663861](https://doi.org/10.1145/3663529.3663861)

Hasal, M., Nowaková, J., Saghair, K. A., Abdulla, H., Snášel, V., & Ogiela, L. (2021). Chatbots: Security, privacy, data protection, and social aspects. *Concurrency and Computation: Practice and Experience, 33*, Article e6426. [https://doi.org/10.1002/cpe.6426](https://doi.org/10.1002/cpe.6426)

Hermes. (2026a). *Evaluación reproducible de modelos con Hermes* [Protocolo técnico]. [https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/ff8587af560abc05c1be628b2349fadd1aaefdcc/documentacion/estudios_32.md](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/ff8587af560abc05c1be628b2349fadd1aaefdcc/documentacion/estudios_32.md)

Hermes. (2026b, 7 de diciembre). *Preparación de los experimentos* [Informe técnico]. [https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/ff8587af560abc05c1be628b2349fadd1aaefdcc/documentacion/preparacion_experimentos_2026_12_07.md](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/ff8587af560abc05c1be628b2349fadd1aaefdcc/documentacion/preparacion_experimentos_2026_12_07.md)

Hermes. (2026c, 2 de diciembre). *Validación de IA y SSH* [Informe técnico]. [https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/ff8587af560abc05c1be628b2349fadd1aaefdcc/documentacion/validacion_ia_ssh_2026_12_02.md](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/ff8587af560abc05c1be628b2349fadd1aaefdcc/documentacion/validacion_ia_ssh_2026_12_02.md)

Hukal, P., Berente, N., Germonprez, M., & Schecter, A. (2019). Bots coordinating work in open source software projects. *Computer, 52*(9), 52–60. [https://doi.org/10.1109/MC.2018.2885970](https://doi.org/10.1109/MC.2018.2885970)

Idhom, M., Alit, R., Wahanani, H. E., & Fauzi, A. (2018). Implementation system Telegram bot for monitoring Linux server. In *International Conference on Science and Technology (ICST 2018)* (pp. 1089–1093). Atlantis Highlights in Engineering (AHE), vol. 1. [https://doi.org/10.2991/icst-18.2018.219](https://doi.org/10.2991/icst-18.2018.219) [VERIFICAR] DOI.

Iparraguirre-Villanueva, O., Obregon-Palomino, L., Pujay-Iglesias, W., Sierra-Liñan, F., & Cabanillas-Carbonell, M. (2023). Productivity of incident management with conversational bots: A review. *IAES International Journal of Artificial Intelligence, 12*(4), 1543–1556. [https://doi.org/10.11591/ijai.v12.i4.pp1543-1556](https://doi.org/10.11591/ijai.v12.i4.pp1543-1556)

Jiang, Y., Zhang, C., He, S., Yang, Z., Ma, M., Qin, S., Kang, Y., Dang, Y., Rajmohan, S., Lin, Q., & Zhang, D. (2024). Xpert: Empowering incident management with query recommendations via large language models. In *2024 IEEE/ACM 46th International Conference on Software Engineering (ICSE ’24)*. [https://doi.org/10.1145/3597503.3639081](https://doi.org/10.1145/3597503.3639081) [VERIFICAR] paginación editorial.

Joshi, A., DSouza, C., Jain, S., & Channappagoudar, M. (2026). TRACE: Traceable root-cause analysis with calibrated evidence-grounded agents. In *Proceedings of the 2026 Conference on Empirical Methods in Natural Language Processing: Industry Track* (pp. 2279–2289). Association for Computational Linguistics. [https://doi.org/10.18653/2026.emnlp-industry.135](https://doi.org/10.18653/2026.emnlp-industry.135) [VERIFICAR] DOI y denominación editorial completa del congreso.

Lai, G.-H., Ma, S.-P., & Li, A.-Y. (2025). LLM-powered ChatOps approach to microservice deployment pipeline automation and monitoring. In *2025 IEEE International Conference on E-Business Engineering (ICEBE)*. IEEE. [https://doi.org/10.1109/ICEBE68123.2025.00012](https://doi.org/10.1109/ICEBE68123.2025.00012) [VERIFICAR] paginación editorial.

Laitinen, K., Laaksonen, S.-M., & Koivula, M. (2021). Slacking with the bot: Programmable social bot in virtual team interaction. *Journal of Computer-Mediated Communication, 26*(6), 343–361. [https://doi.org/10.1093/jcmc/zmab012](https://doi.org/10.1093/jcmc/zmab012)

Lambiase, S., Catolino, G., Palomba, F., & Ferrucci, F. (2025). Motivations, challenges, best practices, and benefits for bots and conversational agents in software engineering: A multivocal literature review [Preprint]. arXiv:2409.11864v2. [VERIFICAR] revista o congreso y DOI.

Lebeuf, C., Storey, M.-A., & Zagalsky, A. (2018). Software bots. *IEEE Software, 35*(1), 18–23. [https://doi.org/10.1109/MS.2017.4541027](https://doi.org/10.1109/MS.2017.4541027) [VERIFICAR] volumen, número y DOI.

Lebeuf, C., Zagalsky, A., Foucault, M., & Storey, M.-A. (2019). Defining and classifying software bots: A faceted taxonomy. In *2019 IEEE/ACM 1st International Workshop on Bots in Software Engineering (BotSE)* (pp. 1–6). [https://doi.org/10.1109/BotSE.2019.00008](https://doi.org/10.1109/BotSE.2019.00008)

Leite, L., Rocha, C., Kon, F., Milojicic, D., & Meirelles, P. (2019). A survey of DevOps concepts and challenges. *ACM Computing Surveys, 52*(6), Article 127. [https://doi.org/10.1145/3359981](https://doi.org/10.1145/3359981)

Lewandowski, T., Kučević, E., Leible, S., Poser, M., & Böhmann, T. (2023). Enhancing conversational agents for successful operation: A multi-perspective evaluation approach for continuous improvement. *Electronic Markets, 33*, artículo 39. [https://doi.org/10.1007/s12525-023-00662-3](https://doi.org/10.1007/s12525-023-00662-3)

Li, J., Ying, S., Li, T., & Tian, X. (2025). TraceDAE: Trace-based anomaly detection in microservice systems via dual autoencoder. *IEEE Transactions on Network and Service Management, 22*(5), 4884–4897. [https://doi.org/10.1109/TNSM.2025.3583213](https://doi.org/10.1109/TNSM.2025.3583213)

Ling, E. C., Tussyadiah, I., Tuomi, A., Stienmetz, J., & Ioannou, A. (2021). Factors influencing users’ adoption and use of conversational agents: A systematic review. *Psychology & Marketing*. [https://doi.org/10.1002/mar.21491](https://doi.org/10.1002/mar.21491) [VERIFICAR] volumen, número y paginación editorial definitiva.

Lu, R., Lu, Y., Jiang, Y., Xue, G., & Huang, P. (2025). One-size-fits-none: Understanding and enhancing slow-fault tolerance in modern distributed systems. In *22nd USENIX Symposium on Networked Systems Design and Implementation* (pp. 359–378). [https://www.usenix.org/conference/nsdi25/presentation/lu](https://www.usenix.org/conference/nsdi25/presentation/lu)

Lyu, J., You, M., Irvene, C., Jung, M., Narmore, T., Shapiro, J., Marshall, L., Samal, S., Manousakis, I., Hsu, L., Subbarayalu, P., Raniwala, A., Warrier, B., Bianchini, R., Schroeder, B., & Berger, D. S. (2023). Hyrax: Fail-in-place server operation in cloud platforms. In *17th USENIX Symposium on Operating Systems Design and Implementation* (pp. 287–304). [https://www.usenix.org/conference/osdi23/presentation/lyu](https://www.usenix.org/conference/osdi23/presentation/lyu)

Lyu, B., He, H., & Wang, X. (2026). Knsight: Self-evolving agentic system for production cloud root cause analysis. In *Proceedings of the 2026 Conference on Empirical Methods in Natural Language Processing: Industry Track* (pp. 145–171). Association for Computational Linguistics. [https://doi.org/10.18653/2026.emnlp-industry.10](https://doi.org/10.18653/2026.emnlp-industry.10) [VERIFICAR] DOI y denominación editorial completa del congreso.

Mariani, M. M., Hashemi, N., & Wirtz, J. (2023). Artificial intelligence empowered conversational agents: A systematic literature review and research agenda. *Journal of Business Research, 161*, artículo 113838. [https://doi.org/10.1016/j.jbusres.2023.113838](https://doi.org/10.1016/j.jbusres.2023.113838)

Mohamad Suhaili, S., Salim, N., & Jambli, M. N. (2021). Service chatbots: A systematic review. *Expert Systems With Applications, 184*, artículo 115461. [https://doi.org/10.1016/j.eswa.2021.115461](https://doi.org/10.1016/j.eswa.2021.115461)

Mosquera, D., Ruiz, M., Willi, L., Riedel, T., Mann, O., & Hanin, M. (2026). Eliciting requirements for a conversational agent to assist the software staging process in DevOps. In *2026 IEEE International Requirements Engineering Conference (RE)*. [https://doi.org/10.1109/RE68928.2026.00033](https://doi.org/10.1109/RE68928.2026.00033) [VERIFICAR] nombre exacto del congreso y paginación editorial.

Mulyana, E., Hakimi, R., & Hendrawan. (2018). Bringing automation to the classroom: A ChatOps-based approach. In *2018 4th International Conference on Wireless and Telematics (ICWT)* (pp. 1–6). [https://doi.org/10.1109/ICWT.2018.8527810](https://doi.org/10.1109/ICWT.2018.8527810) [VERIFICAR] paginación editorial y DOI.

O’Connor, R. V., Elger, P., & Clarke, P. M. (2017). Continuous software engineering—A microservices architecture perspective. *Journal of Software: Evolution and Process, 29*(11). [https://doi.org/10.1002/smr.1866](https://doi.org/10.1002/smr.1866) [VERIFICAR] DOI, por discrepancia en el prefijo impreso.

Ouaddi, C., Benaddi, L., & Jakimi, A. (2024). Architecture, tools, and DSLs for developing conversational agents: An overview. *Procedia Computer Science, 231*, 293–298. [https://doi.org/10.1016/j.procs.2023.12.206](https://doi.org/10.1016/j.procs.2023.12.206)

Panda, P., Magazine, R., Devaguptapu, C., Takemori, S., & Sharma, V. (2025). Adaptive LLM routing under budget constraints. In *Findings of the Association for Computational Linguistics: EMNLP 2025* (pp. 23934–23949). Association for Computational Linguistics. [https://doi.org/10.18653/v1/2025.findings-emnlp.1301](https://doi.org/10.18653/v1/2025.findings-emnlp.1301) [VERIFICAR] DOI.

Pasquini, D., Kornaropoulos, E. M., Ateniese, G., Akgul, O., Theocharis, A., & Efstathopoulos, P. (2026). When AIOps become “AI oops”: Subverting LLM-driven IT operations via telemetry manipulation. In *35th USENIX Security Symposium (USENIX Security 26)* (pp. 4841–4860). USENIX Association. [https://www.usenix.org/conference/usenixsecurity26/presentation/pasquini](https://www.usenix.org/conference/usenixsecurity26/presentation/pasquini) [VERIFICAR] año, edición del congreso, paginación editorial y URL.

Pattnayak, P. (2026). When LLM plans fail: Solver-verified remediation under operational constraints. In *Proceedings of the 2026 Conference on Empirical Methods in Natural Language Processing: Industry Track* (pp. 2453–2472). Association for Computational Linguistics. [https://doi.org/10.18653/2026.emnlp-industry.146](https://doi.org/10.18653/2026.emnlp-industry.146) [VERIFICAR] DOI y denominación editorial completa del congreso.

Peng, Z., & Ma, X. (2019). Exploring how software developers work with mention bot in GitHub. *CCF Transactions on Pervasive Computing and Interaction*. [https://doi.org/10.1007/s42486-019-00013-2](https://doi.org/10.1007/s42486-019-00013-2) [VERIFICAR] volumen, número y paginación editorial.

Pham, L., Zhang, H., Ha, H., Salim, F., & Zhang, X. (2025). RCAEval: A benchmark for root cause analysis of microservice systems with telemetry data. In *Companion proceedings of the ACM Web Conference 2025* (pp. 777–780). Association for Computing Machinery. [https://doi.org/10.1145/3701716.3715290](https://doi.org/10.1145/3701716.3715290)

Rohmawati, L., Nugroho, M. A., & Wagito. (2023). Implementasi chatbot pada WhatsApp untuk monitoring sumber daya server. *Journal of Information System Management, 4*(2), 107–112. [https://doi.org/10.24076/joism.2023v4i2.960](https://doi.org/10.24076/joism.2023v4i2.960) [VERIFICAR] DOI.

Santhanam, S., Hecking, T., Schreiber, A., & Wagner, S. (2022). Bots in software engineering: A systematic mapping study. *PeerJ Computer Science, 8*, Article e866. [https://doi.org/10.7717/peerj-cs.866](https://doi.org/10.7717/peerj-cs.866)

Sarda, K., Namrud, Z., Litoiu, M., Shwartz, L., & Watts, I. (2024). Leveraging large language models for the auto-remediation of microservice applications: An experimental study. In *Companion proceedings of the 32nd ACM International Conference on the Foundations of Software Engineering* (pp. 358–369). Association for Computing Machinery. [https://doi.org/10.1145/3663529.3663855](https://doi.org/10.1145/3663529.3663855)

Savary-Leblanc, M., Burgueño, L., Cabot, J., Le Pallec, X., & Gérard, S. (2023). Software assistants in software engineering: A systematic mapping study. *Software: Practice and Experience, 53*, 856–892. [https://doi.org/10.1002/spe.3170](https://doi.org/10.1002/spe.3170)

Sebastian, G. (2023). Privacy and data protection in ChatGPT and other AI chatbots: Strategies for securing user information. *International Journal of Security and Privacy in Pervasive Computing, 15*(1). [https://doi.org/10.4018/IJSPPC.325475](https://doi.org/10.4018/IJSPPC.325475) [VERIFICAR] año de publicación.

Shahin, M., Babar, M. A., & Zhu, L. (2017). Continuous integration, delivery and deployment: A systematic review on approaches, tools, challenges and practices. *IEEE Access, 5*, 3909–3943. [https://doi.org/10.1109/ACCESS.2017.2685629](https://doi.org/10.1109/ACCESS.2017.2685629) [VERIFICAR] volumen, paginación editorial y DOI.

Somashekar, G., Tandon, K., Kini, A., Chang, C.-C., Husak, P., Bhagwan, R., Das, M., Gandhi, A., & Natarajan, N. (2024). OPPerTune: Post-deployment configuration tuning of services made easy. In *21st USENIX Symposium on Networked Systems Design and Implementation* (pp. 1101–1120). [https://www.usenix.org/conference/nsdi24/presentation/somashekar](https://www.usenix.org/conference/nsdi24/presentation/somashekar)

Storey, M.-A., Serebrenik, A., Rosé, C. P., Zimmermann, T., & Herbsleb, J. D. (Eds.). (2019). BOTse: Bots in software engineering. *Dagstuhl Reports, 9*(11), 84–96. [https://doi.org/10.4230/DagRep.9.11.84](https://doi.org/10.4230/DagRep.9.11.84)

Storey, M.-A., & Zagalsky, A. (2016). Disrupting developer productivity one bot at a time. In *FSE ’16* (pp. 928–931). [https://doi.org/10.1145/2950290.2983989](https://doi.org/10.1145/2950290.2983989)

Sun, X., Ma, W., Gu, J. T., Ma, Z., Chajed, T., Howell, J., Lattuada, A., Padon, O., Suresh, L., Szekeres, A., & Xu, T. (2024). Anvil: Verifying liveness of cluster management controllers. In *18th USENIX Symposium on Operating Systems Design and Implementation* (pp. 649–666). [https://www.usenix.org/conference/osdi24/presentation/sun-xudong](https://www.usenix.org/conference/osdi24/presentation/sun-xudong)

Wang, S.-K., Ma, S.-P., Chao, C.-H., & Lai, G.-H. (2023). Low-code ChatOps for microservices systems using service composition. In *2023 IEEE International Conference on E-Business Engineering (ICEBE)* (pp. 55–62). IEEE. [https://doi.org/10.1109/ICEBE59045.2023.00026](https://doi.org/10.1109/ICEBE59045.2023.00026)

Wang, S.-K., Ma, S.-P., Lai, G.-H., & Chao, C.-H. (2024). ChatOps for microservice systems: A low-code approach using service composition and large language models. *Future Generation Computer Systems, 161*, 518–530. [https://doi.org/10.1016/j.future.2024.07.029](https://doi.org/10.1016/j.future.2024.07.029)

Wang, X., Liu, Y., Cheng, W., Zhao, X., Chen, Z., Yu, W., Fu, Y., & Chen, H. (2025). MixLLM: Dynamic routing in mixed large language models. In *Proceedings of the 2025 Conference of the Nations of the Americas Chapter of the Association for Computational Linguistics: Human Language Technologies (Volume 1: Long Papers)* (pp. 10912–10922). Association for Computational Linguistics. [https://doi.org/10.18653/v1/2025.naacl-long.545](https://doi.org/10.18653/v1/2025.naacl-long.545) [VERIFICAR] DOI.

Wang, Z., Hu, H., Kong, L., Kang, X., Ma, T., Xiang, Q., Li, J., Lu, Y., Song, Z., Yang, P., Wu, J., Yang, Y., Ma, T., Liu, Z., Zeng, X., Cai, D., & Chen, G. (2024). Diagnosing application-network anomalies for millions of IPs in production clouds. In *2024 USENIX Annual Technical Conference* (pp. 885–899). https://www.usenix.org/conference/atc24/presentation/wang-zhe

Wessel, M., de Souza, B. M., Steinmacher, I., Wiese, I. S., Polato, I., Chaves, A. P., & Gerosa, M. A. (2018). The power of bots: Understanding bots in OSS projects. *Proceedings of the ACM on Human-Computer Interaction, 2*(CSCW), artículo 182. [https://doi.org/10.1145/3274451](https://doi.org/10.1145/3274451)

Xiong, Y., Jiang, Y., Yang, Z., Qu, L., Zhao, G., Liu, S., Zhong, D., Pinzur, B., Zhang, J., Wang, Y., Jose, J., Pourreza, H., Baxter, J., Datta, K., Ram, P., Melton, L., Chau, J., Cheng, P., Xiong, Y., & Zhou, L. (2024). SuperBench: Improving cloud AI infrastructure reliability with proactive validation. In *2024 USENIX Annual Technical Conference* (pp. 835–850). [https://www.usenix.org/conference/atc24/presentation/xiong](https://www.usenix.org/conference/atc24/presentation/xiong)

Yang, J., Chen, Y.-L., Por, L. Y., & Ku, C. S. (2023). A systematic literature review of information security in chatbots. *Applied Sciences, 13*, artículo 6355. [https://doi.org/10.3390/app13116355](https://doi.org/10.3390/app13116355)

Yang, J., Guo, Y., Chen, Y., & Zhao, Y. (2024). MicroNet: Operation aware root cause identification of microservice system anomalies. *IEEE Transactions on Network and Service Management, 21*(4), 4255–4267. [https://doi.org/10.1109/TNSM.2024.3387552](https://doi.org/10.1109/TNSM.2024.3387552)

Yang, Y., Deng, Y., Xiong, Y., Li, B., Xu, H., & Cheng, P. (2026). TSGuard: Automated user-centric incident diagnosis for AI workloads in the cloud. *Proceedings of the ACM on Software Engineering, 3*(FSE), artículo FSE012. [https://doi.org/10.1145/3797149](https://doi.org/10.1145/3797149)

Yang, Z., Guan, H., Nicolet, V., Paulsen, B., Dodds, J., Kroening, D., & Chen, A. (2026). NSync: Automated cloud infrastructure-as-code reconciliation with AI agents. *Proceedings of the ACM on Software Engineering, 3*(ISSTA), Article ISSTA030. [https://doi.org/10.1145/3832121](https://doi.org/10.1145/3832121)

Yu, Z., Ma, M., Zhang, C., Qin, S., Kang, Y., Bansal, C., Rajmohan, S., Dang, Y., Pei, C., Pei, D., Lin, Q., & Zhang, D. (2024). MonitorAssistant: Simplifying cloud service monitoring via large language models. In *FSE Companion ’24* (pp. 38–49). [https://doi.org/10.1145/3663529.3663826](https://doi.org/10.1145/3663529.3663826)

Zhang, L., Jia, T., Jia, M., Wu, Y., Liu, A., Yang, Y., Wu, Z., Hu, X., Yu, P., & Li, Y. (2025). A survey of AIOps in the era of large language models. *ACM Computing Surveys, 58*(2), Article 44. [https://doi.org/10.1145/3746635](https://doi.org/10.1145/3746635)

Zhang, P., Wu, J., He, H., Yan, L., & Li, W. (2026). Topo-MFP: Topology-aware multimodal propagation learning for fault detection and root cause localization in microservice systems. *Journal of King Saud University Computer and Information Sciences, 38*, artículo 780. [https://doi.org/10.1007/s44443-026-01193-5](https://doi.org/10.1007/s44443-026-01193-5)

Zhang, S., Xia, S., Fan, W., Shi, B., Xiong, X., Zhong, Z., Ma, M., Sun, Y., & Pei, D. (2025). Failure diagnosis in microservice systems: A comprehensive survey and analysis. *ACM Transactions on Software Engineering and Methodology, 35*(1), artículo 2. [https://doi.org/10.1145/3715005](https://doi.org/10.1145/3715005)

Zhang, X., Zhao, P., & Jaskolka, J. (2025). Navigating the DevOps landscape. *The Journal of Systems and Software, 223*, artículo 112331. [https://doi.org/10.1016/j.jss.2024.112331](https://doi.org/10.1016/j.jss.2024.112331)

Zheng, M., Wu, G., Zhang, J., Wei, J., Chen, W., Zhu, J., & Liang, Z. (2026). FaultWeave: Bounded resilience testing with failure diagnosis capability for microservice applications. In *Companion proceedings of the 34th ACM International Conference on the Foundations of Software Engineering* (pp. 857–867). Association for Computing Machinery. [https://doi.org/10.1145/3803437.3805257](https://doi.org/10.1145/3803437.3805257)

Zita, W., & Malkawi, M. (2026). An explainable network-aware self-adaptive cyber-resilient architecture using policy-based reinforcement learning. *The Journal of Supercomputing, 82*, artículo 301. [https://doi.org/10.1007/s11227-026-08435-3](https://doi.org/10.1007/s11227-026-08435-3)

Żurkowski, B., & Zieliński, K. (2024). Root cause analysis for cloud-native applications. *IEEE Transactions on Cloud Computing, 12*(1), 232–250. [https://doi.org/10.1109/TCC.2024.3358823](https://doi.org/10.1109/TCC.2024.3358823)

# 13. Material suplementario

## Suplemento A. Trazabilidad del corpus bibliográfico

El inventario registra los 80 PDF retenidos y su relación con el estudio. Las referencias de la sección 12 corresponden a las 80 obras del corpus, todas citadas en el texto, más tres documentos técnicos de Hermes. Las entradas de este suplemento se identifican por el nombre del archivo y su aporte temático. Las referencias 03 y 04 estudian ChatOps4Msa y deben revisarse conjuntamente cuando se compare su evidencia. Las copias 03 y 05 corresponden a vistas editoriales.

### ChatOps y operación remota

| Ref. | Tema del PDF |
| - | - |
| 01 | Monitoreo de recursos de servidores por WhatsApp |
| 02 | Monitoreo Linux mediante bot de Telegram |
| 03 | ChatOps4Msa mediante composición de servicios y LLM |
| 04 | ChatOps4Msa de bajo código mediante composición de servicios |
| 05 | PipelineBot para automatización y monitoreo de despliegues |
| 06 | ChatOps para automatización en el aula |
| 07 | Requisitos de un agente conversacional para staging |
| 08 | Agentes conversacionales en entornos virtuales de investigación |

### DevOps y bots de software

| Ref. | Tema del PDF |
| - | - |
| 09 | Conceptos y desafíos de DevOps |
| 10 | Ingeniería de software continua con microservicios |
| 11 | Migración a arquitectura cloud-native y DevOps |
| 12 | Panorama de DevOps |
| 13 | Revisión sistemática sobre integración, entrega y despliegue continuos |
| 14 | Mapeo sistemático de bots en ingeniería de software |
| 15 | Motivaciones, desafíos y beneficios de bots en ingeniería de software |
| 16 | Mapeo sistemático de asistentes de software |
| 17 | Fundamentos sobre bots de software |
| 18 | Taxonomía facetada de bots |
| 19 | Impacto de bots sobre productividad de desarrollo |
| 20 | Coordinación mediante bots en proyectos abiertos |
| 21 | Uso de bots en proyectos de código abierto |
| 22 | Informe del seminario Dagstuhl BOTse |
| 23 | Interacción con bots programables en Slack |
| 24 | Uso de bots de menciones en GitHub |

### Agentes conversacionales, usabilidad y seguridad

| Ref. | Tema del PDF |
| - | - |
| 25 | Objetivos, tecnologías y desafíos en agentes conversacionales |
| 26 | Service chatbots: A systematic review |
| 27 | Arquitecturas, herramientas y lenguajes para agentes conversacionales |
| 28 | Revisión de agentes conversacionales habilitados por IA |
| 29 | Factores de adopción y uso de agentes conversacionales |
| 30 | Escala de usabilidad de chatbots |
| 31 | Evaluación operativa de agentes conversacionales |
| 32 | Seguridad, privacidad y protección de datos en chatbots |
| 33 | Revisión de seguridad de la información en chatbots |
| 34 | Protección de datos en ChatGPT y otros chatbots |
| 35 | RESTler y pruebas con estado en API REST |
| 36 | Propiedades de seguridad de API REST en la nube |
| 37 | Productividad en gestión de incidentes con bots conversacionales |

### AIOps, diagnóstico y remediación

| Ref. | Tema del PDF |
| - | - |
| 38 | Revisión conjunta de MLOps y AIOps |
| 39 | Detección de anomalías en registros con LLM |
| 40 | Revisión de AIOps en la era de los LLM |
| 41 | Experimento de autorremediación de microservicios con LLM |
| 42 | RCACopilot para análisis de causa raíz en la nube |
| 43 | NSync y reconciliación de infraestructura como código |
| 44 | TSGuard para diagnóstico en cargas de IA |
| 45 | X-Lifecycle para gestión de incidentes en la nube |
| 46 | MonitorAssistant para monitoreo de servicios |
| 47 | Xpert y recomendación de consultas operativas |
| 48 | Autorrecuperación de proyectos de infraestructura como código |
| 49 | Verificación de planes de remediación bajo restricciones |
| 50 | Knsight para diagnóstico agéntico en la nube |

### Detección y análisis de causa raíz

| Ref. | Tema del PDF |
| - | - |
| 51 | Análisis de causa raíz en aplicaciones cloud-native |
| 52 | FAMOS y fusión multimodal para diagnóstico |
| 53 | MicroNet e identificación de causa raíz |
| 54 | TraceDAE y detección de anomalías en trazas |
| 55 | Revisión de diagnóstico en microservicios |
| 56 | TraceDiag y diagnóstico de causa raíz a escala |
| 57 | MTG_CD y clasificación de fallos mediante grafos |
| 58 | Marco multiagente para análisis de causa raíz |
| 59 | AutoARTS para etiquetado de causas de incidentes |
| 60 | Tolerancia a fallos lentos en sistemas distribuidos |
| 61 | TRACE y diagnóstico con evidencia trazable |
| 62 | Topo-MFP y localización de fallos con datos multimodales |
| 63 | RCAEval y evaluación reproducible de diagnóstico |

### Enrutamiento de modelos

| Ref. | Tema del PDF |
| - | - |
| 64 | IPR y enrutamiento según calidad y coste |
| 65 | Enrutamiento adaptativo bajo restricciones presupuestarias |
| 66 | MixLLM y selección dinámica de modelos |
| 67 | BEST-Route y asignación de cómputo de inferencia |

### Resiliencia y verificación

| Ref. | Tema del PDF |
| - | - |
| 68 | Revisión de anomalías y causa raíz en microservicios |
| 69 | Pruebas de resiliencia mediante ingeniería del caos |
| 70 | FaultWeave y pruebas acotadas de resiliencia |
| 71 | Revisión de autorrecuperación con IA en edge y nube |
| 72 | Arquitectura resiliente con aprendizaje por refuerzo |
| 73 | Revisión de fallos TIC y estrategias de recuperación |
| 74 | Autorrecuperación para continuidad de datos industriales |
| 75 | OPPerTune y ajuste posterior al despliegue |
| 76 | SuperBench y validación proactiva de infraestructura |
| 77 | Diagnóstico de anomalías de red a escala de nube |
| 78 | Hyrax y operación tolerante a fallos de servidores |
| 79 | Anvil y verificación de vivacidad de controladores |
| 80 | Integridad de telemetría en operaciones asistidas por LLM |

## Suplemento B. Campos mínimos por ensayo

**Tabla 2**

*Registro para la trazabilidad de la continuidad*

| Bloque | Campos que deben conservarse |
| - | - |
| Identificación | ID de ensayo, caso, servidor anonimizado, repetición, flujo asignado y versión del software. |
| Ejecución | Perfil inicial, perfil alternativo, fallo observado, momento de detección y acciones confirmadas. |
| Verificación | Criterio, momento, resultado, evidencia y estado final de la tarea. |
| Escalamiento | Motivo, canal, momento de emisión, estado de entrega y evidencia de intervención si existe. |
| Recursos | Tiempos, operaciones y consumo por agente en su unidad documentada. |