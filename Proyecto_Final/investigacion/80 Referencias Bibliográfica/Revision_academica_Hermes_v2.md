# Revisión académica de Resiliencia agéntica

## 1. Resumen de hallazgos

- El manuscrito contiene 80 obras del corpus y 3 documentos técnicos de Hermes en la sección 12. Las secciones 1, 2 y 5 cubren las 80 obras; las subsecciones 2.1–2.4 originales cubren 71. La reescritura incorpora las nueve restantes.
- La mayoría de las afirmaciones técnicas se sostiene. Las principales imprecisiones mezclan DevOps con ChatOps, ajuste de configuración con autorrecuperación y factibilidad de planes con verificación de la ejecución.
- En 5.1, tres fuentes quedan agrupadas al final de una afirmación propia de Hermes. Deben vincularse a los antecedentes que realmente sostienen.
- Knsight firma **Bo Lyu**. La variante «Bo Lv» aparece en referencias a otros trabajos, en la pág. PDF 8 de esa misma copia.
- Las fechas, los congresos y los DOI declarados para RESTler y Checking Security Properties of Cloud Service REST APIs quedan **no verificado en el PDF**. Lo mismo ocurre con el año asignado a la obra de Sebastian.
- El manuscrito carece de título y la campaña principal está pendiente. Conviene presentarlo como protocolo experimental, con análisis y tamaño muestral definidos antes de ejecutar.

## 2. Tarea 1. Cotejo de citas y afirmaciones

Las páginas se cuentan desde la primera hoja de cada PDF, incluida la portada editorial cuando existe. Se distingue paginación impresa cuando aporta claridad. El veredicto considera el respaldo de la proposición y la identificación de la fuente, incluidos autor y año. Las repeticiones con el mismo alcance se agrupan. Las incidencias aparecen primero. Se revisaron el manuscrito adjunto y los 80 PDF del proyecto.

| Ref NN | Cita en el texto | Afirmación del artículo | Veredicto | Evidencia del PDF | Corrección propuesta |
| --- | --- | --- | --- | --- | --- |
| Ref 41 | § 5.1. Sarda et al., 2024 | La cita agrupada al final del párrafo parece fundamentar el seguimiento de la tarea en Hermes. | no respaldada | Pág. PDF 1, resumen; 10, conclusión | Atribuir a la fuente la autorremediación con playbooks. Redactar el seguimiento en Hermes como requisito propio del protocolo. |
| Ref 49 | § 5.1. Pattnayak, 2026 | La cita agrupada puede atribuir al estudio una validación del resultado operativo y del seguimiento en Hermes. | no respaldada | Pág. PDF 1, resumen y contribuciones | Citarla inmediatamente tras la afirmación sobre factibilidad del plan y distinguir el seguimiento de Hermes. |
| Ref 65 | § 5.1. Panda et al., 2025 | La cita agrupada parece sustentar la transferencia de una tarea en curso en Hermes. | no respaldada | Pág. PDF 1–2, resumen e introducción | Atribuirle selección bajo presupuesto. El relevo operativo de Hermes debe quedar como objeto de evaluación. |
| Ref 03 | § 1. S.-K. Wang et al., 2024 | ChatOps4Msa incorpora modelos de lenguaje para expresar operaciones e integra monitoreo, pruebas y alertas. | imprecisa | Pág. PDF 1, resumen de la ficha editorial | La ficha confirma lenguaje natural e intenciones funcionales. La condición «herramientas autorizadas» de la introducción queda no verificado en el PDF como propiedad evaluada. Atribuir al trabajo solo la interacción en lenguaje natural y la integración de herramientas. |
| Ref 05 | § 1. Lai et al., 2025 | PipelineBot permite generar, supervisar y modificar flujos de despliegue con LLM. | imprecisa | Pág. PDF 1, resumen de IEEE Xplore | La ficha confirma generación, supervisión y modificación. «Herramientas autorizadas», en la introducción, queda no verificado en el PDF como propiedad evaluada. Mantener la descripción de PipelineBot y atribuir el control de autorización a Hermes. |
| Ref 09 | § 1. Leite et al., 2019 | DevOps y ChatOps integran herramientas y operaciones en flujos compartidos. | imprecisa | Pág. PDF 1, resumen y mapa conceptual descrito | Respalda integración y automatización en DevOps. Usar las refs. 03–04 para la implementación conversacional de ChatOps. |
| Ref 12 | § 1. X. Zhang et al., 2025 | DevOps y ChatOps integran herramientas y operaciones en flujos compartidos. | imprecisa | Pág. PDF 1, Context y Objective del resumen | La revisión se centra en variantes de DevOps. Para sostener la parte de ChatOps, citar los estudios que implementan esa integración. |
| Ref 26 | § 2.3. Suhaili et al., 2021 | Se revisa el diseño y la investigación de chatbots de servicio. | imprecisa | Pág. PDF 1, resumen y firma de autores | El aporte está respaldado. El encabezado abreviado y el nombre completo respaldan tratar «Mohamad Suhaili» como apellido en la cita. |
| Ref 34 | § 2.4. Sebastian, 2023 | Se discuten estrategias para proteger información compartida con asistentes de IA. | imprecisa | Pág. PDF 1–2, resumen e introducción | El contenido está respaldado. El año de esta obra es no verificado en el PDF. Citar Sebastian (s. f.) si se conserva esa copia como única fuente. |
| Ref 35 | § 2.4. Atlidakis et al., 2019 | RESTler usa secuencias de solicitudes con estado para probar API REST. | imprecisa | Pág. PDF 1–2, resumen y descripción del algoritmo | El método está respaldado. Año, congreso y DOI son no verificado en el PDF. Con la misma autoría y sin fecha, distinguir esta obra como s. f.-b. |
| Ref 36 | § 2.4. Atlidakis et al., 2020 | Se formulan propiedades comprobables de seguridad para API de servicios en la nube. | imprecisa | Pág. PDF 1–2, resumen y contribuciones | El método está respaldado. Año, congreso y DOI son no verificado en el PDF. Con la misma autoría y sin fecha, distinguir esta obra como s. f.-a. |
| Ref 38 | § 2.2. Diaz-de-Arcaya et al., 2023 | Las revisiones de AIOps abordan monitoreo, detección, diagnóstico y respuesta. | imprecisa | Pág. PDF 1, resumen y alcance | Esta revisión estudia conjuntamente oportunidades, desafíos y líneas de MLOps y AIOps. Para la clasificación específica de tareas, usar la ref. 40. |
| Ref 50 | § 2.2. Lv et al., 2026 | Knsight interpreta telemetría para diagnosticar fallos en producción. | imprecisa | Pág. PDF 1, firma y resumen, p. impresa 145 | La afirmación técnica se sostiene. Corregir la cita a Lyu et al. (2026), por Bo Lyu. |
| Ref 71 | § 1. Bonilla et al., 2026 | La resiliencia integra recuperación y seguimiento de operaciones afectadas. | imprecisa | Pág. PDF 1, resumen de revisión | El PDF sustenta autorrecuperación con IA en el continuo edge–cloud. El seguimiento de la tarea tras un fallo del agente debe formularse como objeto del protocolo. |
| Ref 73 | § 1. Adel et al., 2025 | La resiliencia digital exige recuperación y seguimiento de operaciones afectadas. | imprecisa | Pág. PDF 1, resumen y objetivo | El PDF respalda el análisis de interrupciones TIC y estrategias de recuperación. El seguimiento de tareas tras fallo del agente debe presentarse como decisión de Hermes. |
| Ref 75 | § 2.4. Somashekar et al., 2024 | Se trata la autorrecuperación también mediante ajuste de configuración tras el despliegue. | imprecisa | Pág. PDF 2, resumen e introducción, p. impresa 1101 | OPPerTune estudia ajuste operativo de parámetros y desempeño posterior al despliegue. Describirlo como antecedente distinto de recuperación tras fallo. |
| Ref 80 | § 2.4. Pasquini et al., 2026 | La manipulación de telemetría puede desviar decisiones de operación asistida por LLM. | imprecisa | Pág. PDF 1–2, resumen e introducción | El hallazgo está respaldado. Año 2026 y datos de publicación de la versión citada son no verificado en el PDF. Usar Pasquini et al. (s. f.) para esta copia. |
| Ref 01 | § 2.1. Rohmawati et al., 2023 | Monitoreo de servidores por WhatsApp. | correcta | Pág. PDF 1–2, resumen y diseño del bot | Mantener. |
| Ref 02 | § 2.1. Idhom et al., 2018 | Monitoreo de servidores Linux mediante Telegram. | correcta | Pág. PDF 1 y 5, resumen y conclusión | Mantener. |
| Ref 03 | § 2.1. S.-K. Wang et al., 2024 | ChatOps4Msa amplía la integración con interacción en lenguaje natural. | correcta | Pág. PDF 1, resumen de la ficha editorial | Mantener el alcance de la ficha. |
| Ref 04 | § 2.1. S.-K. Wang et al., 2023 | ChatOps4Msa compone servicios con bajo código y ofrece monitoreo, pruebas y alertas. | correcta | Pág. PDF 1, resumen; 7, conclusión | Mantener. |
| Ref 05 | § 2.1. Lai et al., 2025 | PipelineBot genera configuraciones y permite supervisar o modificar flujos. | correcta | Pág. PDF 1, resumen de IEEE Xplore | Mantener. |
| Ref 06 | § 2.1. Mulyana et al., 2018 | La mensajería sirve para automatizar tareas administrativas en educación. | correcta | Pág. PDF 1, resumen; 2, módulos del bot | Mantener. |
| Ref 07 | § 2.1. Mosquera et al., 2026 | Se elicitan requisitos de asistencia para recopilar y evaluar evidencia en staging. | correcta | Pág. PDF 1, resumen e introducción | Mantener. |
| Ref 08 | § 2.1. Assante et al., 2026 | El despliegue de agentes en entornos virtuales plantea autenticación, extensibilidad e integración. | correcta | Pág. PDF 1, resumen y recepción del artículo | Mantener. |
| Ref 10 | § 1. O’Connor et al., 2017 | La integración operativa se apoya en ingeniería continua y microservicios. | correcta | Pág. PDF 1, resumen e introducción | Mantener. |
| Ref 11 | § 1. Balalaie et al., 2016 | Los microservicios y DevOps se vinculan en una migración cloud-native. | correcta | Pág. PDF 1–2, entradilla y caso Backtory | Mantener. |
| Ref 13 | § 1. Shahin et al., 2017 | La integración, entrega y despliegue continuos fundamentan la automatización de flujos. | correcta | Pág. PDF 1–2, resumen, introducción y Figura 1 | Mantener. |
| Ref 14 | § 2.1. Santhanam et al., 2022 | El mapeo sistemático clasifica usos de bots en ingeniería de software. | correcta | Pág. PDF 1, Background y Methods | Mantener. |
| Ref 15 | § 2.1. Lambiase et al., 2025 | La revisión multivocal sintetiza motivaciones, desafíos, prácticas y beneficios. | correcta | Pág. PDF 1–2, resumen e introducción | Mantener. |
| Ref 16 | § 2.1. Savary-Leblanc et al., 2023 | El mapeo clasifica asistentes en ingeniería de software. | correcta | Pág. PDF 1, resumen; 2, objetivo | Mantener. |
| Ref 17 | § 2.1. Lebeuf et al., 2018 | Los bots pueden asistir a usuarios y equipos. | correcta | Pág. PDF 1–2, introducción y ejemplos | Mantener. |
| Ref 18 | § 2.1. Lebeuf et al., 2019 | La taxonomía distingue bots según función e interacción. | correcta | Pág. PDF 1, resumen; sección de taxonomía | Mantener. |
| Ref 19 | § 2.1. Storey & Zagalsky, 2016 | Se plantea estudiar efectos de los bots sobre desarrolladores y equipos. | correcta | Pág. PDF 1, resumen | Mantener. |
| Ref 20 | § 2.1. Hukal et al., 2019 | Los bots coordinan actividades de proyectos abiertos. | correcta | Pág. PDF 2, inicio del manuscrito y argumento central | Mantener. |
| Ref 21 | § 2.1. Wessel et al., 2018 | Se caracterizan roles y usos de bots en proyectos abiertos. | correcta | Pág. PDF 1, resumen; 2, introducción | Mantener. |
| Ref 22 | § 2.1. Storey et al., 2019 | El seminario Dagstuhl recoge una agenda de investigación sobre bots. | correcta | Pág. PDF 1, resumen y objetivos | Mantener. |
| Ref 23 | § 2.1. Laitinen et al., 2021 | Se analiza la interacción de equipos con un bot programable de Slack. | correcta | Pág. PDF 1, resumen | Mantener. |
| Ref 24 | § 2.1. Peng & Ma, 2019 | Se estudia cómo los desarrolladores utilizan un bot de recomendaciones basado en menciones. | correcta | Pág. PDF 1–2, resumen y diseño del estudio | Mantener. |
| Ref 25 | § 2.3. Allouch et al., 2021 | Se revisan tecnologías y retos de los agentes conversacionales. | correcta | Pág. PDF 1–2, resumen y alcance | Mantener. |
| Ref 27 | § 2.3. Ouaddi et al., 2024 | Se describen arquitecturas, herramientas y lenguajes de agentes conversacionales. | correcta | Pág. PDF 1, resumen | Mantener. |
| Ref 28 | § 2.3. Mariani et al., 2023 | Se organizan tendencias de investigación en agentes conversacionales con IA. | correcta | Pág. PDF 1, resumen y agenda | Mantener. |
| Ref 29 | § 2.3. Ling et al., 2021 | Se identifican factores de adopción y uso de agentes conversacionales. | correcta | Pág. PDF 1, resumen | Mantener. |
| Ref 30 | § 2.3. Borsci et al., 2022 | Se propone una escala específica para evaluar usabilidad de chatbots. | correcta | Pág. PDF 1, resumen | Mantener. |
| Ref 31 | § 2.3. Lewandowski et al., 2023 | Se propone una evaluación continua desde varias perspectivas. | correcta | Pág. PDF 1, resumen | Mantener. |
| Ref 32 | § 2.4. Hasal et al., 2021 | Se discuten privacidad y protección de datos en chatbots. | correcta | Pág. PDF 1, título y resumen | Mantener. |
| Ref 33 | § 2.4. J. Yang et al., 2023 | Se sistematizan amenazas y medidas de protección en chatbots. | correcta | Pág. PDF 1, resumen | Mantener. |
| Ref 37 | § 2.1. Iparraguirre-Villanueva et al., 2023 | La revisión sistematiza el uso de bots conversacionales en gestión de incidentes. | correcta | Pág. PDF 1, resumen y palabras clave | Mantener. |
| Ref 39 | § 2.2. De la Cruz Cabello et al., 2025 | Se estudia detección de anomalías en registros mediante LLM. | correcta | Pág. PDF 1, resumen | Mantener. |
| Ref 40 | § 2.2. L. Zhang et al., 2025 | La revisión distingue tareas operativas de monitoreo, diagnóstico y respuesta con LLM. | correcta | Pág. PDF 1, resumen; preguntas sobre tareas y evaluación | Mantener. |
| Ref 41 | § 2.2. Sarda et al., 2024 | Se generan y ejecutan playbooks para autorremediación de microservicios. | correcta | Pág. PDF 1, resumen; 10, conclusión | Mantener. |
| Ref 42 | § 2.2. Y. Chen et al., 2024 | RCACopilot usa LLM para el diagnóstico de causa raíz en incidentes de nube. | correcta | Pág. PDF 1, resumen | Mantener. |
| Ref 43 | § 2.2. Z. Yang et al., 2026 | NSync reconcilia infraestructura como código mediante agentes. | correcta | Pág. PDF 1, resumen | Mantener. |
| Ref 44 | § 2.2. Y. Yang et al., 2026 | TSGuard diagnostica incidentes observados por usuarios de cargas de IA. | correcta | Pág. PDF 1, resumen | Mantener. |
| Ref 45 | § 2.2. Goel et al., 2024 | Se usan datos de varias etapas del ciclo de vida para apoyar la gestión de incidentes. | correcta | Pág. PDF 1, resumen; 10, conclusión | Mantener. |
| Ref 46 | § 2.2. Yu et al., 2024 | MonitorAssistant analiza anomalías para facilitar el monitoreo de servicios en la nube. | correcta | Pág. PDF 1, resumen; 10, conclusión | Mantener. |
| Ref 47 | § 2.2. Jiang et al., 2024 | Xpert recomienda consultas para investigar incidentes. | correcta | Pág. PDF 1, resumen; 11, conclusión | Mantener. |
| Ref 48 | § 2.2. Diaz-de-Arcaya et al., 2024 | Se explora la reparación de proyectos de infraestructura como código mediante LLM restringidos. | correcta | Pág. PDF 1, resumen | Mantener. |
| Ref 49 | § 2.2. Pattnayak, 2026 | Se analiza la factibilidad de planes de remediación bajo restricciones. | correcta | Pág. PDF 1, resumen | Mantener. |
| Ref 51 | § 2.2. Żurkowski & Zieliński, 2024 | Se propone análisis de causa raíz para aplicaciones cloud-native. | correcta | Pág. PDF 1, resumen, p. impresa 232 | Mantener. |
| Ref 52 | § 2.2. Duan et al., 2025 | FAMOS integra trazas, registros y métricas para diagnosticar microservicios. | correcta | Pág. PDF 1–2, resumen y planteamiento | Mantener. |
| Ref 53 | § 2.2. J. Yang et al., 2024 | MicroNet considera las operaciones de microservicios en la identificación de causa raíz. | correcta | Pág. PDF 1, resumen, p. impresa 4255 | Mantener. |
| Ref 54 | § 2.2. Li et al., 2025 | TraceDAE aplica autoencoders al análisis de trazas. | correcta | Pág. PDF 1, resumen, p. impresa 4884 | Mantener. |
| Ref 55 | § 2.2. S. Zhang et al., 2025 | La revisión organiza el diagnóstico de fallos en microservicios. | correcta | Pág. PDF 1–2, resumen e introducción | Mantener. |
| Ref 56 | § 2.2. R. Ding et al., 2023 | TraceDiag ofrece diagnóstico interpretable para microservicios a gran escala. | correcta | Pág. PDF 1, resumen; 10, conclusión | Mantener. |
| Ref 57 | § 2.2. J. Chen et al., 2024 | MTG_CD usa grafos para clasificar y diagnosticar fallos. | correcta | Pág. PDF 1, resumen | Mantener. |
| Ref 58 | § 2.3. Fu et al., 2026 | El marco multiagente distribuye subtareas entre especialistas de diagnóstico. | correcta | Pág. PDF 1, resumen; 12, conclusión | Mantener. |
| Ref 59 | § 2.2. Dogga et al., 2023 | AutoARTS aporta taxonomía y herramientas para etiquetar causas raíz. | correcta | Pág. PDF 2, resumen, p. impresa 359 | Mantener. |
| Ref 60 | § 1. Lu et al., 2025 | Se estudia tolerancia ante fallos que degradan lentamente sistemas distribuidos. | correcta | Pág. PDF 2, resumen, p. impresa 359 | Mantener. |
| Ref 61 | § 2.2. Joshi et al., 2026 | TRACE propone diagnóstico con conclusiones verificables y evidencia calibrada. | correcta | Pág. PDF 1–2, resumen y Figura 1 | Mantener. |
| Ref 62 | § 2.2. P. Zhang et al., 2026 | Topo-MFP integra topología y datos multimodales para localizar fallos. | correcta | Pág. PDF 1, resumen | Mantener. |
| Ref 63 | § 2.2. Pham et al., 2025 | RCAEval proporciona casos y métodos de referencia para evaluar diagnóstico. | correcta | Pág. PDF 1–2, resumen y descripción del benchmark | Mantener. |
| Ref 64 | § 2.3. Feng et al., 2025 | IPR permite seleccionar modelos según calidad y coste definidos por el usuario. | correcta | Pág. PDF 1, resumen, p. impresa 2484 | Mantener. |
| Ref 65 | § 2.3. Panda et al., 2025 | Se selecciona un modelo adaptativamente bajo restricciones de presupuesto. | correcta | Pág. PDF 1–2, resumen e introducción | Mantener. |
| Ref 66 | § 2.3. X. Wang et al., 2025 | MixLLM estudia el enrutamiento dinámico entre modelos. | correcta | Pág. PDF 1, resumen, p. impresa 10912 | Mantener. |
| Ref 67 | § 2.3. D. Ding et al., 2025 | BEST-Route vincula la selección del modelo con el cómputo de inferencia. | correcta | Pág. PDF 1–2, resumen y Figura 1 | Mantener. |
| Ref 68 | § 2.2. Barata et al., 2026 | Se revisan detección de anomalías e identificación de causa raíz en microservicios. | correcta | Pág. PDF 1, resumen | Mantener. |
| Ref 69 | § 2.4. Botros et al., 2024 | La experimentación adaptativa con fallos se usa para estudiar antifragilidad en la nube. | correcta | Pág. PDF 1, resumen, Context y Objective | Mantener. |
| Ref 70 | § 2.4. Zheng et al., 2026 | FaultWeave explora combinaciones acotadas de fallos y orienta el diagnóstico. | correcta | Pág. PDF 1–2, resumen y planteamiento | Mantener. |
| Ref 72 | § 2.4. Zita & Malkawi, 2026 | Se propone una arquitectura adaptable con políticas aprendidas para resiliencia. | correcta | Pág. PDF 1, resumen | Mantener. |
| Ref 74 | § 2.4. Boluda-Prieto et al., 2026 | Se emplea autorrecuperación para continuidad de datos industriales entre borde y nube. | correcta | Pág. PDF 1, resumen; 12, conclusión | Mantener. |
| Ref 76 | § 2.4. Xiong et al., 2024 | La validación proactiva identifica degradaciones en infraestructura de IA. | correcta | Pág. PDF 2, resumen, p. impresa 835 | Mantener. |
| Ref 77 | § 2.4. Z. Wang et al., 2024 | Se diagnostican anomalías de red que afectan aplicaciones en nubes de producción. | correcta | Pág. PDF 2, resumen, p. impresa 885 | Mantener. |
| Ref 78 | § 1. Lyu et al., 2023 | Hyrax aborda la continuidad operativa de servidores con fallos de hardware. | correcta | Pág. PDF 2, resumen, p. impresa 287 | Mantener. |
| Ref 79 | § 2.4. Sun et al., 2024 | Se verifica que controladores de clúster alcancen el estado deseado. | correcta | Pág. PDF 2, resumen e introducción, p. impresa 649 | Precisar que Anvil verifica vivacidad de la reconciliación bajo supuestos del modelo. La comprobación de Hermes es una decisión del estudio. |

## 3. Tarea 2. Discrepancias y datos faltantes en las referencias

Se cotejaron las 80 entradas del corpus. La tabla incluye únicamente discrepancias, omisiones comprobables y campos editoriales relevantes que la copia no permite certificar. Se normalizan los espacios y los cortes de línea que produce la extracción. Los números de artículo se conservan como tales. Si la copia es un manuscrito o una ficha, se distingue su extensión física del rango de páginas editorial. Los tres documentos técnicos de Hermes están fuera del cotejo bibliográfico al no formar parte del corpus.

| Ref NN | Discrepancia o dato faltante | Dato comprobado en la copia | Ubicación |
| --- | --- | --- | --- |
| Ref 01 | Páginas omitidas y DOI declarado | 107–112. DOI propio, no verificado en el PDF. | 1 y 6, encabezados impresos |
| Ref 02 | Serie y volumen omitidos y DOI declarado | Atlantis Highlights in Engineering (AHE), volumen 1. DOI propio, no verificado en el PDF. | 1 y 5, pie editorial |
| Ref 04 | Páginas omitidas | 55–62. | 1–2 y 8, foliación |
| Ref 05 | Páginas de la publicación omitidas | no verificado en el PDF. Los indicadores 1/2 y 2/2 corresponden a la ficha de IEEE Xplore. | 1–2 |
| Ref 06 | DOI declarado y páginas 1–6 declaradas | DOI y paginación editorial, no verificado en el PDF. La copia tiene seis hojas. El congreso figura en los metadatos del PDF. | 1–6 y metadatos |
| Ref 07 | Nombre exacto del congreso y páginas | no verificado en el PDF. La nota identifica IEEE y el DOI 10.1109/RE68928.2026.00033, sin desplegar el nombre exacto del evento. | 1, nota de manuscrito aceptado |
| Ref 08 | Volumen y número de artículo omitidos | 7, artículo 339. | 1, cabecera |
| Ref 10 | Volumen y número omitidos y DOI discordante | 29(11). La copia imprime «http://dx.doi.org/0.1002/smr.1866». El identificador corregido 10.1002/smr.1866 es no verificado en el PDF. | 1, autocita de la cabecera |
| Ref 11 | Título puntuado de modo distinto, paginación y DOI declarados | El título visible se lee «Microservices Architecture Enables DevOps Migration to a Cloud-Native Architecture». Foliación de esta copia 2–12. Rango editorial 42–52, volumen 33, número 3 y DOI, no verificado en el PDF. | 1–2 y 11, portada y cabeceras |
| Ref 12 | Volumen y número de artículo omitidos | 223, artículo 112331. | 1, pie editorial |
| Ref 13 | Volumen, páginas y DOI declarados | La autocita acredita IEEE Access, 2017. Volumen 5, páginas 3909–3943 y DOI, no verificado en el PDF. | 1, autocita |
| Ref 15 | Tipo de documento, fuente editorial y DOI omitidos | La versión disponible se identifica como arXiv:2409.11864v2 [cs.SE], 17 Mar 2025. Revista o congreso y DOI, no verificado en el PDF. | 1, nota de versión |
| Ref 16 | Volumen y páginas omitidos | 53, 856–892. | 1, pie editorial |
| Ref 17 | DOI, volumen y número declarados | DOI y numeración 35(1), no verificado en el PDF. La copia sí muestra IEEE Software, enero/febrero de 2018, pp. 18–23. | 1–2 y 6, cabecera |
| Ref 18 | Páginas omitidas | 1–6 en la foliación visible de la copia. | 1 y 6 |
| Ref 19 | Páginas omitidas | 928–931. | 1 y 4, foliación impresa |
| Ref 20 | Volumen, número y páginas omitidos | 52(9), 52–60. | 1, cita de la versión publicada |
| Ref 21 | Volumen, número temático y número de artículo omitidos | 2, CSCW, artículo 182. | 1, bloque ACM Reference Format |
| Ref 22 | Volumen, número y páginas omitidos y punto de inicial | 9(11), 84–96. La portada identifica a James D. Herbsleb, con punto tras la segunda inicial en la referencia. | 1, firma y pie editorial |
| Ref 23 | Volumen, número y páginas omitidos | 26, 343–361. El número 6 aparece en la ruta impresa del artículo «/26/6/343/». | 1 y 19, pie y URL impresa |
| Ref 24 | Volumen, número y paginación editorial ausentes | no verificado en el PDF. La cabecera de esta copia no muestra esos campos. | 1 y cabeceras |
| Ref 25 | Volumen y número de artículo omitidos | 21, artículo 8448. | 1, cita editorial |
| Ref 26 | Apellido del primer autor y volumen y artículo omitidos | Sinarwati Mohamad Suhaili. El encabezado abrevia «S. Mohamad Suhaili et al.». Volumen 184, artículo 115461. | 1–2, firma y cabecera |
| Ref 27 | Volumen y páginas omitidos | 231, 293–298. | 1 y 2, cabecera editorial |
| Ref 28 | Volumen y número de artículo omitidos | 161, artículo 113838. | 1, cabecera editorial |
| Ref 29 | Volumen, número y páginas editoriales definitivas ausentes | La primera hoja indica «Psychol Mark. 2021;1–21» y la copia contiene también una página encabezada 700. Volumen, número y rango editorial definitivo, no verificado en el PDF. | 1–2 y última hoja |
| Ref 30 | Volumen y páginas omitidos | 26, 95–119. El año del número es 2022 y la publicación en línea figura en 2021. | 1, pie editorial |
| Ref 31 | Volumen y número de artículo omitidos | 33, artículo 39. | 1, cabecera |
| Ref 33 | Volumen y número de artículo omitidos | 13, artículo 6355. | 1, cita editorial |
| Ref 34 | Año declarado y volumen y número omitidos | Año de esta obra, no verificado en el PDF. La cabecera muestra «Volume 15 • Issue 1» y foliación 1–14. El 2023 en citas del cuerpo corresponde a trabajos mencionados. | 1–2 y última hoja |
| Ref 35 | Año, congreso, páginas editoriales y DOI declarados o ausentes | no verificado en el PDF. La copia acredita título y tres autores, sin ficha editorial identificadora. | 1, portada; 11, cierre |
| Ref 36 | Año, congreso, páginas editoriales y DOI declarados o ausentes | no verificado en el PDF. La copia acredita título y tres autores, sin ficha editorial identificadora. | 1, portada; 11, cierre |
| Ref 39 | Volumen y número de artículo omitidos | 28, artículo 200608. | 1, pie editorial |
| Ref 41 | Páginas omitidas | 358–369. | 1 y 12, foliación |
| Ref 42 | Páginas omitidas | 674–688. | 1 y 15, foliación |
| Ref 44 | Volumen, número temático y artículo omitidos | 3, FSE, artículo FSE012. | 1, bloque ACM Reference Format |
| Ref 45 | Páginas omitidas | 417–428. | 1 y 12, foliación |
| Ref 46 | Autores incompletos o discordantes y páginas omitidas | Tras Yingnong Dang figuran Changhua Pei, Dan Pei, Qingwei Lin y Dongmei Zhang. Páginas 38–49. | 1 y 12, firmas y foliación |
| Ref 47 | Paginación editorial omitida | El bloque ACM declara «13 pages» como extensión. Rango editorial, no verificado en el PDF. | 1, bloque ACM Reference Format |
| Ref 48 | Páginas omitidas | 22–25. | 1 y 4, foliación |
| Ref 49 | DOI declarado y nombre ampliado del evento | DOI, no verificado en el PDF. La cabecera identifica el evento como «EMNLP 2026 Industry Track», pp. 2453–2472. | 1, cabecera |
| Ref 50 | Primer autor, DOI y nombre ampliado del evento | Bo Lyu, por lo que corresponde «Lyu, B.». El encabezado dice «EMNLP 2026 Industry Track», pp. 145–171. DOI, no verificado en el PDF. | 1, firma y cabecera |
| Ref 51 | Volumen, número y páginas omitidos | 12(1), 232–250. | 1 y 19, cabeceras |
| Ref 52 | Páginas omitidas | 2613–2624. | 1–2 y 12, foliación |
| Ref 53 | Volumen, número y páginas omitidos | 21(4), 4255–4267. | 1 y 13, cabeceras |
| Ref 54 | Volumen, número y páginas omitidos | 22(5), 4884–4897. | 1 y 14, cabeceras |
| Ref 55 | Volumen, número y artículo omitidos | 35(1), artículo 2. | 1–2, ficha ACM |
| Ref 56 | Páginas omitidas | 1762–1773. | 1 y 12, foliación |
| Ref 57 | Volumen y número de artículo omitidos | 13, artículo 103. | 1, cabecera |
| Ref 59 | Páginas omitidas y variante de nombre | 359–372. Portada editorial: Richard Costleigh. Firma del artículo: Richie Costleigh. La inicial R. del manuscrito es compatible con ambas variantes. | 1–2 y 15 |
| Ref 60 | Páginas omitidas | 359–378. | 2 y 21, foliación |
| Ref 61 | Inicial del segundo autor, DOI y nombre ampliado del evento | El nombre impreso es Cyrus DSouza, por lo que corresponde «DSouza, C.». El encabezado dice «EMNLP 2026 Industry Track», pp. 2279–2289. DOI, no verificado en el PDF. | 1, firma y cabecera |
| Ref 62 | Nombre de revista, volumen y artículo | La cabecera imprime «Journal of King Saud University Computer and Information Sciences», como texto continuo, volumen 38, artículo 780. | 1–2, cabecera |
| Ref 63 | Páginas omitidas | 777–780. | 1 y 4, foliación |
| Ref 64 | DOI declarado | no verificado en el PDF. Cabecera y páginas 2484–2498 sí están respaldadas. | 1 y 15 |
| Ref 65 | DOI declarado | no verificado en el PDF. Cabecera y páginas 23934–23949 sí están respaldadas. | 1 y 16 |
| Ref 66 | DOI declarado | no verificado en el PDF. Cabecera y páginas 10912–10922 sí están respaldadas. | 1 y 11 |
| Ref 67 | Serie y volumen omitidos y URL declarada | PMLR 267. La URL de icml.cc y un rango editorial distinto de la foliación de esta copia, no verificado en el PDF. | 1, pie editorial; última hoja |
| Ref 68 | Volumen y artículo omitidos | 29, artículo 309. | 1, cabecera |
| Ref 70 | Páginas omitidas | 857–867. | 1 y 11, foliación |
| Ref 71 | Volumen omitido | 198, artículo 108232. | 1, pie editorial |
| Ref 72 | Volumen y número de artículo omitidos | 82, artículo 301. | 1, cabecera |
| Ref 73 | Volumen omitido | 159, artículo 104678. | 1, pie editorial |
| Ref 74 | Volumen y número de artículo omitidos | 213, artículo 111795. | 1, pie editorial |
| Ref 75 | Páginas omitidas | 1101–1120. | 2 y 21, foliación |
| Ref 76 | Páginas omitidas | 835–850. | 2 y 17, foliación |
| Ref 77 | URL y páginas omitidas | 2024 USENIX Annual Technical Conference, como ya indica el manuscrito. Añadir 885–899 y https://www.usenix.org/conference/atc24/presentation/wang-zhe. | 1–2 y 16 |
| Ref 78 | Páginas omitidas | 287–304. | 2 y 19, foliación |
| Ref 79 | Páginas omitidas | 649–666. | 2 y 19, foliación |
| Ref 80 | Año, congreso, páginas y URL declarados | Año, congreso, páginas 4841–4860 y URL de USENIX, no verificado en el PDF. La nota 2 imprime https://arxiv.org/pdf/2508.06394, sin acreditar por sí sola el año ni la edición de congreso de esta copia. | 1–2 y 20 |

## 4. Tarea 3. Secciones 2.1 a 2.4 reescritas

### 2.1. ChatOps y operación remota

La automatización y la colaboración articulan las prácticas de DevOps. Leite et al. (2019) relacionan sus conceptos con las herramientas de automatización, mientras que X. Zhang et al. (2025) examinan sus variantes y su adaptación a distintos escenarios operativos. Shahin et al. (2017) sistematizan prácticas de integración, entrega y despliegue continuos. O’Connor et al. (2017) sitúan esas prácticas en la ingeniería continua de microservicios, y Balalaie et al. (2016) documentan cómo se combinaron DevOps y una migración incremental en un caso de arquitectura cloud-native.

La mensajería ofrece un punto de acceso para operaciones de alcance acotado. Rohmawati et al. (2023) presentan un bot de WhatsApp para monitorear recursos de servidor, e Idhom et al. (2018) aplican Telegram al monitoreo remoto de Linux. La automatización por chat también se ha empleado para coordinar tareas administrativas de un curso, donde el diseño del bot organiza actividades de docentes y estudiantes (Mulyana et al., 2018). Estos casos ilustran cómo una interfaz común puede atender operaciones con distintos propósitos.

En microservicios, S.-K. Wang et al. (2023) integran monitoreo, pruebas y alertas mediante composición de servicios de bajo código. Su trabajo posterior incorpora los LLM para interpretar intenciones expresadas en lenguaje natural dentro de ChatOps4Msa (S.-K. Wang et al., 2024). PipelineBot aplica la interacción conversacional a la generación de configuraciones y la supervisión de despliegues (Lai et al., 2025). La recopilación y evaluación de evidencias de staging plantean requisitos específicos para estos asistentes (Mosquera et al., 2026), y la integración con servicios existentes exige resolver autenticación y extensibilidad (Assante et al., 2026).

Para delimitar qué se delega a un bot, Santhanam et al. (2022) clasifican sus usos en ingeniería de software, y Savary-Leblanc et al. (2023) organizan las capacidades de asistentes de software. Lebeuf et al. (2018) describen su función de apoyo a usuarios y equipos, y Lebeuf et al. (2019) proponen dimensiones para caracterizar su funcionamiento e interacción. Lambiase et al. (2025) reúnen motivos, beneficios y dificultades de adopción, mientras que Storey et al. (2019) recogen preguntas y desafíos de investigación planteados en el seminario Dagstuhl.

La coordinación mediada por bots también depende del trabajo que realizan sus usuarios. Storey y Zagalsky (2016) plantean estudiar sus efectos sobre la productividad. Hukal et al. (2019) examinan la coordinación del trabajo abierto, y Wessel et al. (2018) caracterizan los roles de los bots en esos proyectos. En equipos virtuales, Laitinen et al. (2021) estudian la interacción con un bot programable de Slack, mientras que Peng y Ma (2019) analizan la recomendación de revisores mediante menciones en GitHub. Iparraguirre-Villanueva et al. (2023) reúnen aplicaciones de bots conversacionales en la gestión de incidentes. En este marco, queda por comprobar cómo se sigue una tarea remota tras el fallo del agente hasta confirmar su finalización o la entrega del aviso.

### 2.2. AIOps, diagnóstico y autorremediación

La implantación de AIOps plantea desafíos operativos y organizacionales que Diaz-de-Arcaya et al. (2023) examinan junto con los de MLOps. L. Zhang et al. (2025) distinguen tareas, fuentes de datos y métodos de evaluación para los LLM aplicados a operaciones. En la etapa de observación, De la Cruz Cabello et al. (2025) se concentran en anomalías en registros, mientras que Yu et al. (2024) estudian cómo un asistente facilita el análisis de anomalías de servicio. Jiang et al. (2024) recomiendan consultas para investigar incidentes, y Goel et al. (2024) incorporan datos de distintas etapas del ciclo de vida.

El análisis de causa raíz requiere relacionar los síntomas con posibles orígenes. Y. Chen et al. (2024) usan modelos de lenguaje y datos de diagnóstico en RCACopilot, y Dogga et al. (2023) proponen una taxonomía y herramientas para etiquetar causas en informes de incidentes. Żurkowski y Zieliński (2024) adaptan el análisis a aplicaciones cloud-native. Duan et al. (2025) integran registros, métricas y trazas, mientras que R. Ding et al. (2023) estudian el diagnóstico interpretable basado en trazas a gran escala. Pham et al. (2025) aportan casos y métodos de referencia para que estos resultados se puedan comparar.

Las revisiones de S. Zhang et al. (2025) y Barata et al. (2026) ordenan métodos de diagnóstico y de detección de anomalías en microservicios. Entre los métodos específicos, J. Yang et al. (2024) incorporan información sobre operaciones, Li et al. (2025) analizan trazas mediante autoencoders y J. Chen et al. (2024) emplean representaciones de grafos para clasificar fallos. P. Zhang et al. (2026) combinan topología y datos multimodales. La diversidad de entradas y objetivos obliga a especificar si el resultado que se mide es una anomalía detectada o la localización de su causa.

Los sistemas agénticos permiten estudiar la calidad de la evidencia diagnóstica. Joshi et al. (2026) proponen un análisis guiado por evidencia trazable y calibración. Lyu et al. (2026) convierten la telemetría operativa en representaciones visuales para el diagnóstico en producción. Y. Yang et al. (2026) centran el análisis en incidentes experimentados por usuarios de cargas de IA en la nube. Estos trabajos ofrecen criterios para corroborar conclusiones diagnósticas antes de emplearlas como insumo de una intervención.

La autorremediación añade una acción sobre el entorno. Sarda et al. (2024) evalúan playbooks generados por LLM para intervenir microservicios. Z. Yang et al. (2026) estudian la reconciliación de cambios con la configuración declarativa, y Diaz-de-Arcaya et al. (2024) exploran parches de infraestructura como código con LLM restringidos. Pattnayak (2026) verifica la factibilidad de planes bajo restricciones operativas. Bonilla et al. (2026) sitúan estos enfoques en la literatura sobre autorrecuperación entre el borde y la nube. Para evaluar el fallo del propio agente, el presente estudio sigue la tarea hasta observar una finalización verificada o la entrega del aviso.

### 2.3. Relevo, enrutamiento y supervisión humana

El enrutamiento ofrece criterios para seleccionar el modelo que recibe una solicitud. Feng et al. (2025) condicionan esa decisión a preferencias de calidad y coste, mientras que Panda et al. (2025) estudian una selección adaptativa bajo restricciones presupuestarias. X. Wang et al. (2025) plantean enrutamiento dinámico en un conjunto de modelos, y D. Ding et al. (2025) integran la elección del modelo con la asignación de cómputo de inferencia. Estos criterios informan la selección del respaldo, que en el protocolo se activa después de registrar el estado de una tarea interrumpida.

La coordinación entre agentes y la interacción con el operador resuelven necesidades distintas. Fu et al. (2026) distribuyen subtareas de diagnóstico entre agentes especializados, lo que aporta un antecedente de coordinación. Allouch et al. (2021) revisan tecnologías y desafíos de interacción, y Mohamad Suhaili et al. (2021) sintetizan problemas de diseño en chatbots de servicio. Ouaddi et al. (2024) describen componentes arquitectónicos y herramientas que permiten implementar esa interacción, incluido el uso de lenguajes específicos del dominio.

La intervención humana requiere que el usuario pueda comprender el estado de la operación y actuar. Mariani et al. (2023) organizan líneas de investigación sobre agentes conversacionales con IA, y Ling et al. (2021) identifican factores de adopción y uso. Borsci et al. (2022) proponen medir la usabilidad de la interacción, mientras que Lewandowski et al. (2023) plantean evaluar el funcionamiento desde varias perspectivas de forma continua. En el estudio, el operador entra en el flujo cuando la tarea debe seguirse tras el fallo del agente hasta confirmar su finalización o documentar que el aviso fue entregado.

### 2.4. Verificación y brecha del estudio

Las pruebas de resiliencia aportan criterios para producir condiciones de fallo reproducibles. Botros et al. (2024) plantean experimentación adaptativa para evaluar la antifragilidad, y Zheng et al. (2026) exploran combinaciones acotadas de fallos para orientar el diagnóstico. Lu et al. (2025) muestran por qué la degradación lenta merece condiciones de prueba diferenciadas. Adel et al. (2025) comparan interrupciones TIC y estrategias de recuperación, y Lyu et al. (2023) estudian la continuidad operativa ante fallos de hardware. Estos ámbitos ayudan a distinguir el fallo del agente de la degradación del servicio administrado.

La evaluación del estado final también depende de qué propiedad se observa. Xiong et al. (2024) estudian validación proactiva para revelar degradaciones en infraestructura de IA, y Sun et al. (2024) verifican la vivacidad de la reconciliación en controladores de clúster. Boluda-Prieto et al. (2026) sitúan la autorrecuperación en la continuidad de datos industriales, mientras que Somashekar et al. (2024) evalúan el ajuste operativo de configuración tras el despliegue. Zita y Malkawi (2026) aplican adaptación mediante políticas aprendidas, y Z. Wang et al. (2024) diagnostican anomalías de red con repercusión en aplicaciones de producción.

Las verificaciones pueden cubrir tanto el comportamiento del servicio como las propiedades de su interfaz. RESTler diseña pruebas mediante secuencias de solicitudes con estado (Atlidakis et al., s. f.-b). El trabajo sobre API de nube formula propiedades de seguridad comprobables para esas interfaces (Atlidakis et al., s. f.-a). En la interacción conversacional, Hasal et al. (2021) examinan privacidad y protección de datos, J. Yang et al. (2023) clasifican amenazas y medidas de protección y Sebastian (s. f.) estudia estrategias para proteger información de usuarios de asistentes de IA.

La evidencia operativa debe poder corroborarse. Pasquini et al. (s. f.) muestran que la manipulación de telemetría puede influir en las decisiones de agentes de AIOps. Para este protocolo, esa observación motiva una comprobación independiente del resultado y un registro diferenciado del aviso. La brecha específica es el seguimiento de la misma tarea después del fallo del agente inicial, hasta acreditar su finalización o la entrega de un aviso de intervención.

## 5. Tarea 4. Pendientes por prioridad

1. **Declarar el alcance como protocolo experimental.** El estudio principal aún carece de observaciones por intento. La sección 4 contiene texto y evidencia técnica de base, aunque permanece vacía de resultados de esa campaña. Antes de la entrega, confirmar los requisitos de la convocatoria para protocolos. Diferenciar la validación funcional, la preparación y el experimento confirmatorio. El manuscrito menciona 32 incidentes en el catálogo y 32 comprobaciones reales en la validación. Son recuentos de conceptos distintos. Se mantienen las 386 pruebas, 2 VPS y 3 proveedores como cifras declaradas por el artículo. Su verificación independiente es no verificado en el PDF del corpus.
2. **Fijar el desenlace principal y las preguntas.** PI1: ¿qué proporción alcanza finalización verificada tras el fallo en cada flujo y qué proporción acredita ejecución por la IA de respaldo? PI2: ¿cuánto tiempo transcurre entre el fallo y la finalización verificada dentro de la ventana común? PI3: ¿qué proporción de los casos elegibles recibe un aviso entregado y con qué latencia? PI4: ¿qué proporción de fallos queda sin atención comprobada al cierre? Vincular cada PI con la Tabla 1 y declarar si PI4 es el desenlace primario. La finalización atribuible al respaldo es específica del flujo con IA alternativa. La comparación pareada requiere un desenlace observable en ambos flujos.
3. **Definir hipótesis compatibles con el comparador.** H1: el flujo con relevo aumenta la proporción de tareas con finalización verificada en la ventana, con independencia de quién complete la tarea. H2: reduce el tiempo hasta la finalización verificada dentro del horizonte predefinido. H3: satisface el objetivo de entrega y oportunidad de los avisos, con metas definidas antes del ensayo y entre casos elegibles. H4: reduce los fallos sin atención comprobada respecto del flujo de agente único con aviso. Identificar como exploratorias las hipótesis sin potencia suficiente. Si los dos flujos generan distintos casos elegibles para aviso, interpretar su comparación como condicionada a la elegibilidad y reportar además los conteos sobre todos los fallos iniciales.
4. **Operacionalizar las cuatro inyecciones de fallo.** Registrar para cada una el punto de inyección, el disparador, la señal comprobable, las acciones previas y el estado esperado. Para indisponibilidad antes de actuar, simular una respuesta de indisponibilidad antes de invocar las herramientas. Para interrupción durante una tarea, detener la ejecución en un punto predefinido del laboratorio después de una acción registrada. Para salida inválida, entregar una respuesta que el validador rechace según un criterio predefinido. Para ausencia de respuesta, demorar una respuesta de prueba hasta superar el límite del protocolo. Incluir controles de restauración del entorno y verificación de si se aplicaron cambios.
5. **Cerrar el tamaño muestral planeado.** Los 32 incidentes describen el tamaño del catálogo. El número de bloques confirmatorios requiere un cálculo propio. Declarar qué incidentes, fallos, servidores, pares de configuraciones y repeticiones serán elegibles. Un bloque emparejado produce dos intentos, uno por flujo. Informar el número de combinaciones efectivamente planeadas, el número de pares completos objetivo, el efecto mínimo relevante y la proporción esperada de pares discordantes. Si faltan insumos, justificar una fase piloto y fijar criterios de dimensionamiento antes de pasar a confirmación.
6. **Preespecificar el análisis estadístico.** Reportar proporciones, denominadores e intervalos de confianza del 95 %. Para desenlaces binarios con pares completos independientes, usar McNemar exacta y un intervalo para la diferencia pareada. Cuando varios pares compartan caso o servidor, tratar esa dependencia en la estimación e indicar la unidad de remuestreo o el modelo. Para los tiempos, definir el horizonte común y cómo se representan las tareas que no terminan. Reportar el análisis sobre pares con finalización en ambos flujos como secundario si excluye fallos. Para PI3, separar elegibilidad, aceptación técnica, entrega, lectura y resolución manual. Predefinir exclusiones, datos incompletos, resultados inconclusos y ajuste por multiplicidad si hay más de un contraste confirmatorio.
7. **Añadir título.** Se propone «Resiliencia agéntica en la administración remota de infraestructura TIC: protocolo experimental del relevo entre agentes y el aviso al administrador». El subtítulo es una recomendación editorial.
8. **Precisar implicaciones y límites del resumen.** El resumen ya declara que el relevo integral está pendiente y delimita el entorno. Añadir como implicación que la evaluación permite distinguir tareas completadas, avisos efectivamente entregados y fallos sin atención comprobada. Como limitación, indicar que la evidencia funcional previa no estima la eficacia comparativa ni la oportunidad del escalamiento.
9. **Corregir las referencias y la atribución de 5.1 antes de circular el manuscrito.** Sincronizar las citas con los cambios de la tabla de metadatos, mantener iniciales distintivas y evitar usar una referencia bibliográfica como evidencia de una propiedad todavía no observada de Hermes.
