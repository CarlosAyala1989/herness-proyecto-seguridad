---
title: "Diseño y seguridad de Hermes"
subtitle: "Especificación SRS / SAD · Persona 2 · Versión 2.0"
autores: "Ahmed Hasan Akhtar Oviedo 
Gabriela Luzkalid Gutierrez Mamani 
Sebastián Nicolas Fuentes Avalos 
Mayra Fernanda Chire Ramos 
Carlos Daniel Ayala Ramos "
date: "10 de diciembre de 2026"
lang: es-PE
---

**Universidad Privada de Tacna · Facultad de Ingeniería · Escuela Profesional de Ingeniería de Sistemas**

Curso: Seguridad de Tecnologías de Información. Docente: Dr. Renzo Alberto Taco Coayla.

**Proyecto:** Resiliencia agéntica en la administración remota de infraestructura TIC.

**Línea base:** Hermes 0.14.1, rama main, commit `e8b7dba9c027d88f9d84c71a9864843237429c8b`. [Repositorio](https://github.com/CarlosAyala1989/herness-proyecto-seguridad) · [Sitio académico](https://carlosayala1989.github.io/herness-proyecto-seguridad/).

# 1. Objeto y alcance documental

El documento reconstruye requisitos del sistema existente y sus vistas de diseño. La arquitectura corresponde a un núcleo modular con servicios de aplicación, adaptadores de entrada/salida, persistencia relacional y procesos trabajadores. El informe utiliza código y configuración versionados, documentación del equipo y registros de aceptación publicados. Las cifras de configuración corresponden a valores iniciales; los resultados de prueba tienen fecha y entorno. La Unidad II describe una topología de cinco VPS como diseño de referencia, mientras la aceptación funcional documentada identifica dos VPS Linux. El alcance de la revisión no incluye una sesión SSH, consulta de la MariaDB desplegada, captura actual de puertos, ni credenciales de la infraestructura. La ficha de verificación complementaria identifica las evidencias operativas que no constan en los registros disponibles. El esquema SQL se deriva de las migraciones 0001–0013, no de SHOW CREATE TABLE sobre una base viva.

La guía docente exige documento de diseño, arquitectura, red, despliegue, seguridad y pruebas en /diseno, con aportes para GitHub Pages (D07–D08). El plan de pruebas y manual técnico pertenecen a Persona 3; esta entrega define requisitos, reglas, vistas y criterios vinculados con esos insumos. El título de investigación no equivale a una afirmación de conmutación multiagente: la política experimental utiliza un participante por ensayo y cierra la autonomía al pedir ayuda. La operación manual, el registro de errores, el monitoreo y la reversión de despliegues son capacidades diferenciadas.

**Convención de evidencia.** Código/migraciones: contrato implementado. Configuración: valor inicial de instalación, no valor leído del host. Validación documentada: resultado reportado por el equipo, fechado. El informe mantiene la diferencia en todas sus vistas.

# 2. Fase 1 — Ficha técnica y configuración de infraestructura

| Nodo/artefacto | Característica documentada | Evidencia y alcance | Fuente |
| --- | --- | --- | --- |
| Controlador Hermes | Host Linux de instalación, procesos Python 3.12 y systemd; ruta predeterminada ~/.local/share/hermes. | Definición del instalador; hostname/IP y ruta efectiva sin registro disponible. | F03; F07; D02; D03 |
| MariaDB | mariadb:11.8.9; contenedor hermes-base-datos, red hermes-red, volumen hermes-datos-mariadb. | Compose: 127.0.0.1:3378 → 3306 por defecto; revisión 0013 reportada el 02/12. | F06; F22; D03 |
| VPS-M / MAYRA | Linux; SSH real; laboratorio Debian hermes-estudios:2. | Validación del 02/12; preparación del 07/12; casos WEB-01 a WEB-03 en F-01. | F22; F23; D05 |
| VPS-G / GABRIELA | Linux; SSH real; laboratorio Debian hermes-estudios:2. | Misma evidencia de aceptación y preparación que VPS-M. | F22; F23; D05 |
| Laboratorio local | Casos 4–24 de F-01; contenedores Debian con Nginx, Python, Supervisor y SQLite. | 1 CPU, 512 MiB, 128 PID, volumen 16 MiB/256 inodos son límites del contenedor de referencia, no hardware VPS. | F28; F68; D05 |
| Entorno WSL Ubuntu | Python 3.12.16; commit f9f5b88; ejecución de pruebas automatizadas del 10/12. | 487/491 unitarias; 5/26 integración aprobadas, 2 omitidas, 19 bloqueadas. | D04 |


## 2.1 Servicios de instalación

| Unidad/artefacto | Proceso | Puerto/canal | Alcance |
| --- | --- | --- | --- |
| hermes-base-datos.service | docker compose; hermes-base-datos | 3306 interno / 3378 loopback predeterminado | Unidad definida; estado saludable reportado en revisiones históricas, sin consulta actual. |
| hermes-api.service | Uvicorn / FastAPI | 127.0.0.1:8000 predeterminado | Unidad definida; /salud y OpenAPI. |
| hermes-telegram.service | aplicacion.interfaces.telegram | HTTPS saliente 443 | Canal implementado, habilitación por configuración. |
| hermes-slack.service | aplicacion.interfaces.slack | HTTPS/WSS saliente 443 | Canal implementado, habilitación por configuración. |
| hermes-monitoreo.service | aplicacion.monitoreo | SSH destino y TCP local BD | Trabajador definido, habilitación por configuración. |
| hermes-tareas.service | aplicacion.tareas | SSH destino y TCP local BD | Trabajador definido, habilitación por configuración. |
| Docker en laboratorio | hermes-estudios:2; Nginx, backend Python, SQLite, Supervisor | Red del contenedor aislada; sin puertos publicados | Instalación y ensayos documentados en F-01. |


## 2.2 Alcance por plataforma

| Dimensión | Linux | Windows Server |
| --- | --- | --- |
| Controlador | Instalador Ubuntu 24.04 / Debian 12 y 13 con systemd. | Windows cliente opera vía mensajería o SSH local hacia controlador; instalador define Linux. |
| Operación remota | Adaptador Linux: Bash, systemctl y utilidades del sistema; aceptación real VPS-M/VPS-G. | Adaptador Windows: PowerShell, OpenSSH y cmdlets; contratos y pruebas simuladas. |
| Usuarios / servicios / diagnóstico | Cuentas, grupos, servicios y métricas normalizadas. | Contratos equivalentes; privilegios y capacidades del OS delimitan ejecución. |
| Archivos | SFTP y verificaciones POSIX de propietario/permisos de directorio. | SFTP y validación de ruta; ACL NTFS dependen de administración del servidor. |
| Despliegues | Archivo único, respaldo y hash, reversión ante fallo capturado. | Plantilla por SO y contrato de reversión; aceptación real Windows excluida del ensayo del 02/12. |


## 2.3 Evidencia de validación

| Fecha/entorno | Resultado | Interpretación |
| --- | --- | --- |
| 02/12/2026 · VPS-M y VPS-G | 32 comprobaciones reales; 386 unitarias; 38 operaciones SSH del backend sobre dos conexiones. | Capacidad y archivos verificados para Codex, Antigravity y Kiro; cuentas y servicio temporal, sin producción (F22). |
| 07/12/2026 · VPS-M/VPS-G | 15 perfiles con diagnóstico de conexión, acción estructurada y medición; preparación de 32 casos. | Preparación técnica, no resolución de 32 casos (F23). |
| 10/12/2026 · WSL Ubuntu / f9f5b88 | 487/491 unitarias aprobadas; 4 fallidas (instalador DEF-001); 5/26 integraciones aprobadas, 2 omitidas y 19 bloqueadas por dependencias. | Pruebas locales documentadas por Persona 3; no equivale a certificación de la rama revisada ni a aceptación de VPS/canales (D04). |
| 10/12/2026 · F-01 v2.0 | 484/486 resultados; 431 éxitos, 10 fracasos, 29 ayudas, 10 errores configuración, 2 infraestructura, 2 cancelaciones. | 24 casos y 6 configuraciones Codex/Antigravity; 431/470 = 91,7% evaluables; limpieza verificada 484/484 (D05). |


## 2.4 Restricciones operativas

La instalación publica API y base de datos en loopback; los bots inician conexiones salientes. El SSH ordinario usa clave o agente; el alta Linux mediante contraseña autoriza una clave dedicada y no convierte la sesión ordinaria en autenticación por contraseña. El catálogo cerrado valida parámetros y permisos; la operación avanzada ejecutar_comando_ssh constituye una excepción explícita con permiso propio y confirmación. El script no se confina a las raíces SFTP. Una desconexión no prueba que una mutación se haya deshecho. El despliegue de archivo único restaura ante errores capturados, con verificación; el corte brusco del proceso queda fuera de esa garantía. Las entregas de mensajería son al menos una vez en la ventana entre envío y acuse persistido. Los trabajadores y BD forman parte del plano de control; su diseño no aporta alta disponibilidad por clúster. El benchmark limita la estabilidad a la ventana final y excluye fallos de hardware, kernel y red del host.

# 3. Fase 2 — Especificación de requisitos (SRS)

## 3.1 Requisitos funcionales

Los códigos RF identifican la reconstrucción de esta versión y enlazan con reglas RN del mismo número. Los nombres de módulo se expresan relativos a aplicacion/.

| Código | Requerimiento | Descripción | Funcionalidad/módulo existente |
| --- | --- | --- | --- |
| RF-01 | Autenticación local | Valida credenciales HTTP Basic por solicitud y el estado activo del usuario mediante Argon2. | seguridad/autenticacion.py; seguridad/contrasenas.py |
| RF-02 | Inventario de servidores y grupos | Consulta, crea, actualiza y elimina registros; asocia servidores a grupos. | rutas/inventario.py; servicios/gestor_inventario.py |
| RF-03 | Gestión de acceso | Crea y modifica usuarios, consulta roles y permisos, asigna y retira roles. | rutas/acceso.py; servicios/gestor_acceso.py |
| RF-04 | Conexión remota | Comprueba identidad y acceso mediante SSH a destinos registrados. | rutas/conexiones.py; conexiones/transporte_ssh.py |
| RF-05 | Diagnóstico y capacidad | Consulta disponibilidad, CPU, RAM, disco, uptime, sistema e identidad. | adaptadores/diagnostico.py; acciones/registro.py |
| RF-06 | Procesos, red y eventos | Consulta procesos, puertos y eventos; termina el proceso identificado. | adaptadores/operaciones.py; acciones/registro.py |
| RF-07 | Servicios remotos | Consulta, inicia, detiene y reinicia servicios de sistema. | acciones/registro.py; adaptadores/linux.py; adaptadores/windows.py |
| RF-08 | Reinicio de servidor | Solicita reinicio remoto controlado. | acciones/registro.py; servicios/gestor_acciones.py |
| RF-09 | Operaciones múltiples | Ejecuta una acción sobre selección de servidores, grupo o activos con resultado por destino. | servicios/gestor_acciones_multiples.py; rutas/acciones.py |
| RF-10 | Canal Telegram | Recibe operaciones en conversación privada y devuelve resultados. | interfaces/telegram/bot.py; servicios/gestor_telegram.py |
| RF-11 | Canal Slack | Interpreta /hermes y botones en mensajes directos mediante Socket Mode. | interfaces/slack/bot.py; servicios/gestor_slack.py |
| RF-12 | Monitoreo | Sondea disponibilidad, CPU, memoria, disco y servicios críticos. | monitoreo/motor.py; monitoreo/evaluador.py; servicios/gestor_configuracion_monitoreo.py |
| RF-13 | Notificación de alertas | Persiste aperturas y recuperaciones y entrega notificaciones a suscripciones activas. | monitoreo/notificaciones.py; modelos/monitoreo.py |
| RF-14 | Tareas programadas | Crea, consulta y cancela tareas de una vez o intervalo, con historial. | servicios/gestor_tareas.py; tareas/motor.py; rutas/tareas.py |
| RF-15 | Cuentas de sistema | Consulta, crea deshabilitada, bloquea, habilita, cambia grupos y elimina cuentas locales. | adaptadores/usuarios.py; acciones/registro.py |
| RF-16 | SFTP | Consulta, descarga y carga archivos dentro de raíces autorizadas. | servicios/gestor_archivos.py; seguridad/rutas_remotas.py |
| RF-17 | Aplicaciones administradas | Registra plantillas de archivo único y aplicaciones asociadas a servidor. | servicios/gestor_despliegues.py; rutas/despliegues.py |
| RF-18 | Despliegue y reversión | Instala archivo, crea respaldo previo, verifica SHA-256 y servicio configurado; restaura ante fallo capturado. | servicios/gestor_despliegues.py; modelos/despliegue.py |
| RF-19 | Auditoría | Registra decisiones y resultados de acciones; consulta historial paginado. | servicios/auditoria.py; servicios/consulta_auditoria.py; rutas/auditoria.py |
| RF-20 | Selección de IA | Selecciona Codex CLI, Antigravity CLI o Kiro CLI, modelo y esfuerzo compatible desde /ia. | interfaces/telegram/ia.py; servicios/ia_local.py; servicios/gestor_telegram.py |
| RF-21 | Herramientas efímeras de IA | Ofrece acceso a inventario y acciones por socket Unix de sesión; reutiliza conexiones SSH. | servicios/sesion_ia.py; servicios/instrucciones_ia.py |
| RF-22 | Script SSH avanzado | Ejecuta script Bash o PowerShell mediante ejecutar_comando_ssh. | acciones/registro.py; servicios/gestor_acciones.py |
| RF-23 | Resultado de IA | Comunica el resultado o error del modelo seleccionado y registra el estado de la tarea. | interfaces/telegram/ia.py; servicios/gestor_telegram.py |
| RF-24 | Ensayos controlados | Planifica y ejecuta incidentes aislados con un perfil asignado por ensayo. | servicios/estudios/planificacion.py; servicios/estudios/ejecucion.py |
| RF-25 | Evaluación y evidencia experimental | Evalúa funcionalidad, seguridad y estabilidad al cierre; guarda diario y JSON y verifica limpieza. | servicios/estudios/agente.py; servicios/estudios/ejecucion.py; servicios/estudios/informes.py |
| RF-26 | Salud del backend | Expone /salud y comprueba conectividad de MariaDB. | rutas/salud.py; base_datos.py |
| RF-27 | Operación manual independiente de IA | Expone acciones determinísticas por API, Telegram y Slack sin invocar modelo. | rutas/acciones.py; servicios/gestor_mensajeria.py; servicios/gestor_acciones.py |


## 3.2 Requisitos no funcionales

Los valores medibles se extraen de configuracion.py y del contrato del laboratorio. No constituyen objetivos de SLA ni medición de producción.

| Código | Atributo | Requerimiento | Descripción y medida | Módulo |
| --- | --- | --- | --- | --- |
| RNF-01 | Seguridad | Identidad | Argon2 protege hashes; HTTP Basic se restringe al enlace local de la instalación. | autenticacion.py; contrasenas.py; instalar_local.sh |
| RNF-02 | Seguridad | Autenticidad SSH | known_hosts y huella SHA-256 del destino; clave o agente SSH para sesión ordinaria. | conexiones/transporte_ssh.py |
| RNF-03 | Seguridad | Autorización | RBAC con 3 roles iniciales y 29 permisos; comprobación por operación. | migraciones 0001–0013; autenticacion.py |
| RNF-04 | Seguridad | Secretos | Referencias SSH en BD; archivos .env y .secretos excluidos de Git; capacidad IA modo 600. | README.md; .gitignore; sesion_ia.py |
| RNF-05 | Seguridad | Control de cambios | Confirmación de cambios sensibles; tokens de un uso en mensajería. | acciones/registro.py; interfaces/telegram; interfaces/slack |
| RNF-06 | Seguridad | Límite de autenticación | 10 intentos por 60 s por origen, valor inicial configurable; estado local al proceso. | configuracion.py; seguridad/limite_autenticacion.py |
| RNF-07 | Seguridad | Aislamiento de BD | 127.0.0.1:3378 → contenedor 3306 por defecto; red hermes-red y no-new-privileges. | infraestructura/compose.yaml |
| RNF-08 | Seguridad | Integridad de datos | SHA-256 de artefacto y respaldo; valida versión vigente y reversión. | gestor_despliegues.py |
| RNF-09 | Seguridad | Rutas | Valida ruta absoluta, raíz permitida y ruta remota canónica; Linux verifica permisos POSIX. | gestor_archivos.py; rutas_remotas.py; transporte_ssh.py |
| RNF-10 | Rendimiento | SSH | Conexión 10 s, autenticación 10 s, operación 15 s y salida 65 536 bytes (valores iniciales). | configuracion.py |
| RNF-11 | Rendimiento | Acciones múltiples | 4 concurrentes; hasta 100 destinos por solicitud; plazo individual 45 s, valores iniciales. | configuracion.py; gestor_acciones_multiples.py |
| RNF-12 | Rendimiento | Transferencias | 8 MiB de tamaño inicial máximo; bloques de 65 536 bytes. | configuracion.py; gestor_archivos.py |
| RNF-13 | Rendimiento | Sesiones IA | 128 herramientas por tarea y plazo 1800 s iniciales; una tarea por instancia IALocal. | configuracion.py; ia_local.py; sesion_ia.py |
| RNF-14 | Disponibilidad | Monitoreo | Ciclo 60 s, 4 concurrentes, plazo 45 s; 3 intentos de notificación, valores iniciales. | configuracion.py; monitoreo/motor.py |
| RNF-15 | Disponibilidad | Tareas persistentes | Revisión cada 15 s; bloqueo 600 s; hasta 20 tareas/ciclo y 2 concurrentes, valores iniciales. | configuracion.py; tareas/motor.py |
| RNF-16 | Disponibilidad | Persistencia | Volumen hermes-datos-mariadb y reinicio del contenedor unless-stopped; healthcheck 10 s. | infraestructura/compose.yaml |
| RNF-17 | Compatibilidad | Linux controlador | Instalador valida Ubuntu 24.04 y Debian 12/13 con systemd; Python 3.12. | instalar.sh; infraestructura/instalar_local.sh; pyproject.toml |
| RNF-18 | Compatibilidad | Adaptadores remotos | Contrato normalizado; Linux Bash/systemctl y Windows Server PowerShell/OpenSSH. | adaptadores/linux.py; adaptadores/windows.py |
| RNF-19 | Mantenibilidad | Capas y evolución | Paquetes de interfaces, servicios, adaptadores y modelos; 13 migraciones; contratos Pydantic. | documentacion/arquitectura.md; migraciones/versiones |
| RNF-20 | Reproducibilidad | Laboratorio experimental | Debian aislado: 1 CPU, 512 MiB, 128 PID, volumen de 16 MiB y 256 inodos; verificación final 30 s por defecto, intervalo 2 s. | documentacion/estudios_32.md; infraestructura/estudio_32_investigacion.json |


## 3.3 Reglas de negocio y seguridad / trazabilidad

Las familias de prueba enlazan con Plan_de_Pruebas (D04) y la ficha F-01 (D05); no equivalen a declarar aprobación de todos los casos.

| RF | Regla | Regla de negocio y seguridad | Familia de verificación |
| --- | --- | --- | --- |
| RF-01 | RN-01 | La cuenta inactiva o credencial inválida genera rechazo y registro de auditoría; no se devuelve el hash. | SEG-01 |
| RF-02 | RN-02 | Exige consultar_inventario o gestionar_inventario según acción; nombre y dirección/puerto son únicos; eliminación confirmada. | Inventario; SEG-01 |
| RF-03 | RN-03 | Exige gestionar_acceso; conserva al menos un administrador activo. | SEG-01 |
| RF-04 | RN-04 | Exige comprobar_conexion; verifica known_hosts y SHA-256; usa clave o ssh-agent. | SSH-01 |
| RF-05 | RN-05 | obtener_diagnostico y obtener_capacidad exigen consultar_diagnostico; las métricas indisponibles se distinguen. | SSH-02 |
| RF-06 | RN-06 | Exige ejecutar_acciones_lectura, consultar_diagnostico, consultar_registros o gestionar_procesos según operación; terminación con PID, identidad de inicio y confirmación. | OPS; seguridad |
| RF-07 | RN-07 | Consulta: consultar_servicios. Cambios: gestionar_servicios y confirmación. | OPS-01 |
| RF-08 | RN-08 | Exige reiniciar_servidor y confirmar=true antes de SSH. | OPS; control negativo |
| RF-09 | RN-09 | Aplica permisos y validación por acción, concurrencia y plazo por destino; conserva fallos individuales. | OPS múltiple |
| RF-10 | RN-10 | ID propietario o ID adicional configurado; los adicionales usan vínculo activo del propietario y se auditan con origen real. Confirmación efímera para mutaciones. | EXT-TG-01 |
| RF-11 | RN-11 | Valida identidad equipo:usuario vinculada y activa; aplica permiso por acción y confirmación de un uso. | EXT-SL-01 |
| RF-12 | RN-12 | Configura umbrales y destinos con gestionar_monitoreo; consulta con consultar_monitoreo; deduplica alertas por clave activa. | Monitoreo |
| RF-13 | RN-13 | Registra fase, estado e intentos; reintentos acotados; el destinatario Telegram automático es propietario. | Monitoreo |
| RF-14 | RN-14 | Exige gestionar_tareas para crear/cancelar y permiso de acción al ejecutar; destinos congelados, ocurrencia única por tarea/fecha, intervalo mínimo 60 s. | Tareas |
| RF-15 | RN-15 | Exige permisos separados de consulta, gestión, protegidos y eliminación; mutaciones confirmadas; cuenta SSH y cuentas protegidas sujetas a validaciones reforzadas. | Usuarios Linux; WIN-01 |
| RF-16 | RN-16 | Permisos consultar_archivos, descargar_archivos, cargar_archivos y gestionar_rutas_archivos; escritura solo en raíces habilitadas; sobrescritura explícita en API. | Archivos |
| RF-17 | RN-17 | Exige gestionar_aplicaciones; plantilla y SO compatibles; nombre único por servidor. | Despliegues |
| RF-18 | RN-18 | Exige desplegar_aplicaciones o revertir_despliegues y confirmación; conserva resultado y verifica recuperación; no equivale a transacción atómica remota. | Despliegues |
| RF-19 | RN-19 | Consulta con consultar_auditoria; almacena actor, recurso, canal, resultado e identificador cuando existe; no contiene contraseñas. | SEG-01; auditoría |
| RF-20 | RN-20 | La identidad admitida resuelve la cuenta propietaria con rol administrador; sesión de IA habilitada y una tarea simultánea por instancia. | IA local |
| RF-21 | RN-21 | Token privado, modo 600, autorización por llamada, límites configurados y cierre de sesión/conexiones. | IA local |
| RF-22 | RN-22 | Exige ejecutar_comandos_ssh y confirmación explícita; audita SHA-256, plazo y código de salida; los privilegios los determina la cuenta remota. | IA y SSH |
| RF-23 | RN-23 | ErrorIALocal se informa al chat con autorización vigente; cancelación registra estado interrumpida; no presenta error como reparación verificada. | IA local |
| RF-24 | RN-24 | Confirma fallo antes de invocar el participante; política sin_intervencion_v1 fija el perfil y separa fases. | F-01 |
| RF-25 | RN-25 | pedir_ayuda cierra autonomía; el éxito exige finalizar, veredicto válido y limpieza; no reintenta ni sustituye modelo. | F-01 |
| RF-26 | RN-26 | SELECT 1 verifica BD; errores no se equiparan a salud. | Salud |
| RF-27 | RN-27 | La operación manual aplica la misma autorización; requiere disponibilidad del núcleo, BD y destino. | OPS-01 |


# 4. SAD — Decisiones y vistas de arquitectura

## 4.1 Patrón arquitectónico y responsabilidades

El sistema organiza puertos e interfaces de entrada/salida alrededor de servicios de aplicación; presenta rasgos de arquitectura hexagonal y separación por capas sin constituir una implementación formal de microservicios. Los procesos FastAPI, Telegram, Slack, monitoreo y tareas comparten código y base de datos. El adaptador de sistema operativo implementa las diferencias de plataforma. Las operaciones del agente atraviesan el mismo núcleo mediante herramientas locales. GitHub Pages sirve únicamente HTML/CSS.

| Paquete / artefacto | Responsabilidad | Tecnología |
| --- | --- | --- |
| index.html / estilos.css | Sitio académico público estático. | HTML/CSS, GitHub Pages |
| aplicacion/rutas y principal.py | API local, rutas y middleware de correlación. | FastAPI, Uvicorn, Pydantic |
| aplicacion/interfaces | Traducción de comandos y mensajes. | python-telegram-bot, Slack Bolt |
| aplicacion/servicios y acciones | Casos de uso, registro de acciones, validación y coordinación. | Python 3.12, asyncio |
| aplicacion/seguridad | Autenticación, autorización, contraseñas y rutas. | HTTP Basic, pwdlib/Argon2 |
| aplicacion/conexiones y adaptadores | Transporte remoto y traducción de plataforma. | AsyncSSH, SFTP, Bash, PowerShell |
| aplicacion/modelos y base_datos.py | Modelo relacional y sesiones asíncronas. | SQLAlchemy, asyncmy, MariaDB |
| migraciones/versiones | Evolución del esquema. | Alembic, 13 revisiones |
| aplicacion/monitoreo y tareas | Trabajadores separados de solicitud HTTP. | asyncio, MariaDB |
| aplicacion/servicios/estudios | Laboratorio, participante, evaluación y métricas. | Docker, JSON/JSONL, Debian |


## 4.2 Vistas técnicas y fuentes Mermaid

El anexo Diagramas_Mermaid.md contiene código de todas las figuras, y cada .mmd es independiente. La Figura 10 completa integra las 22 tablas; las vistas 03 y 04 separan dominios para facilitar lectura.

### Figura 01. Componentes y paquetes

Los canales importan los mismos servicios de aplicación; FastAPI expone rutas HTTP y no actúa como salto obligatorio para los bots o trabajadores. El CLI dispone de cliente HTTP y modo de sesión IA local. Los adaptadores traducen contratos a comandos de sistema y AsyncSSH verifica y transporta la operación. SQLAlchemy/asyncmy conectan con MariaDB; Pydantic valida contratos y Alembic versiona el esquema. La web estática representa documentación pública y no llama al plano administrativo.

Fuente editable: `diagramas/01_componentes_y_paquetes.mmd`.

### Figura 02. Despliegue y topología documentada

La vista física distingue la configuración de instalación definida por systemd y Compose de los destinos Linux acreditados en la validación del 2/12/2026. MariaDB se publica desde 127.0.0.1:3378 al puerto 3306 del contenedor; 8000 y 3378 son valores iniciales y el puerto remoto se obtiene de servidores.puerto_ssh (22 inicial). Las líneas de mensajería representan canales implementados, no una captura de servicios activos. El esquema no asigna el controlador a VPS-M ni VPS-G: el nombre del host controlador, IP, recursos físicos y puertos efectivos no constan en las fuentes de ejecución disponibles. F-01 distingue laboratorio remoto y local.

Fuente editable: `diagramas/02_despliegue_y_topologia_documentada.mmd`.

### Figura 03. Datos: acceso e inventario

La vista identifica diez tablas: usuarios, roles, permisos, sus tres asociaciones de inventario/acceso, grupos_servidores, servidores, identidades_mensajeria y registros_auditoria. La tabla de auditoría referencia opcionalmente al usuario; id_recurso es un identificador polimórfico sin FK física. Las relaciones N:M se materializan en tablas puente de PK compuesta. El diccionario complementario enumera los valores ENUM y las restricciones.

Fuente editable: `diagramas/03_datos_acceso_e_inventario.mmd`.

### Figura 04. Datos: monitoreo, tareas y despliegues

La vista operacional contiene las doce tablas restantes y tres entidades de referencia de la figura anterior. configuraciones_monitoreo e identidades vinculadas a suscripciones tienen relaciones 1 a 0..1 por restricción UNIQUE; alertas, notificaciones, ejecuciones y despliegues conservan historial. ids_servidores se almacena como JSON y no como FK relacional. El archivo 03_ER_completo.mmd une las 22 tablas y todas las FK.

Fuente editable: `diagramas/04_datos_monitoreo_tareas_y_despliegues.mmd`.

### Figura 05. Secuencia: autenticación y permiso

FastAPI aplica la dependencia HTTP Basic en cada solicitud y obtiene usuario y permisos con selectinload, que SQLAlchemy materializa mediante consultas separadas. La autenticación rechazada o permiso denegado escribe registros_auditoria mediante preparar_registro_auditoria y commit. El endpoint GET /api/v1/servidores usa consultar_inventario; el limitador también corta la solicitud al superar su umbral (429). Las operaciones SQL se expresan semánticamente, no como transcripción de una traza SQL capturada.

Fuente editable: `diagramas/05_secuencia_autenticacion_y_permiso.mmd`.

### Figura 06. Secuencia: reinicio de servicio y auditoría

El ejemplo usa la ruta real del motor y la acción reiniciar_servicio. El gestor verifica el permiso gestionar_servicios, el estado del destino, parámetros y confirmación antes del transporte. Linux usa systemctl y Windows Server PowerShell. El resultado normalizado determina el estado de respuesta y de auditoría. La llamada SSH y el commit no constituyen una transacción distribuida. El recorrido equivalente de Telegram/Slack delega al mismo gestor, pero confirma con desafío de un solo uso.

Fuente editable: `diagramas/06_secuencia_reinicio_de_servicio_y_auditoria.mmd`.

### Figura 07. Secuencia: consulta de auditoría

El auditor accede a GET /api/v1/auditoria mediante consultar_auditoria. La consulta usa orden descendente por fecha e identificador, offset y límite de 1–100 (50 inicial). La lectura no ejecuta SSH. La denegación de identidad o permiso se registra; no se atribuye un nuevo registro de éxito a esta consulta cuando el código no lo inserta.

Fuente editable: `diagramas/07_secuencia_consulta_de_auditoria.mmd`.

### Figura 08. Secuencia: sesión de IA desde Telegram

El menú /ia selecciona un único perfil por tarea. GestorTelegram revalida la cuenta propietaria y rol administrador; los IDs adicionales configurados comparten el vínculo. SesionHerramientasIA comprueba token y autorización por llamada, reutiliza SSH y cierra recursos. El error del CLI se comunica al chat con acceso vigente. Esta secuencia no representa un traspaso automático entre modelos ni verificación independiente general de todas las respuestas.

Fuente editable: `diagramas/08_secuencia_sesion_de_ia_desde_telegram.mmd`.

### Figura 09. Secuencia: evaluación experimental

El estudio usa una única configuración asignada por ensayo; la política sin_intervencion_v1 evita sustitución y sondeos durante el participante. El laboratorio valida el servicio antes y después de la intervención, y guarda diario y JSON en .secretos/estudios. F-01 registra el alcance real de 24 casos y 484 resultados. Las métricas experimentales no son tablas MariaDB del esquema administrativo.

Fuente editable: `diagramas/09_secuencia_evaluacion_experimental.mmd`.


### Figura 10. Modelo entidad-relación completo

El modelo integra las 22 tablas de dominio y sus 23 claves foráneas. Fuente editable: `diagramas/03_ER_completo.mmd`.

# 5. Vista de datos — diccionario relacional

**22 tablas de dominio, 183 columnas y 23 claves foráneas.** Se excluye alembic_version por ser metadato de migración. BIGINT, INT, VARCHAR(n), DATETIME, TEXT, FLOAT, ENUM, BOOLEAN y JSON representan tipos declarados por las migraciones. MariaDB materializa BOOLEAN como TINYINT(1) y JSON como alias LONGTEXT con validación JSON; SHOW CREATE TABLE de la instancia identifica su forma física concreta. DateTime(timezone=True) se traduce a DATETIME en dialecto MariaDB sin zona almacenada. PK identifica claves primarias; FK identifica referencias; UK identifica unicidad individual. Las restricciones compuestas se listan aparte.

## permisos

Migración: 0001. UNIQUE: codigo. 

| Columna | Tipo SQL declarado | NULL | Clave / referencia |
| --- | --- | --- | --- |
| id_permiso | BIGINT | No | PK |
| codigo | VARCHAR(100) | No | UK |
| descripcion | VARCHAR(255) | No | — |


## roles

Migración: 0001. UNIQUE: nombre. 

| Columna | Tipo SQL declarado | NULL | Clave / referencia |
| --- | --- | --- | --- |
| id_rol | BIGINT | No | PK |
| nombre | VARCHAR(100) | No | UK |
| descripcion | VARCHAR(255) | No | — |
| es_sistema | BOOLEAN | No | — |


## usuarios

Migración: 0001. UNIQUE: nombre_usuario. 

| Columna | Tipo SQL declarado | NULL | Clave / referencia |
| --- | --- | --- | --- |
| id_usuario | BIGINT | No | PK |
| nombre_usuario | VARCHAR(64) | No | UK |
| nombre_mostrar | VARCHAR(120) | No | — |
| hash_contrasena | VARCHAR(255) | No | — |
| activo | BOOLEAN | No | — |
| creado_en | DATETIME | No | — |
| actualizado_en | DATETIME | No | — |


## grupos_servidores

Migración: 0001. UNIQUE: nombre. 

| Columna | Tipo SQL declarado | NULL | Clave / referencia |
| --- | --- | --- | --- |
| id_grupo | BIGINT | No | PK |
| nombre | VARCHAR(100) | No | UK |
| descripcion | VARCHAR(500) | Sí | — |
| creado_en | DATETIME | No | — |
| actualizado_en | DATETIME | No | — |


## servidores

Migración: 0001. UNIQUE: nombre; direccion, puerto_ssh. CHECK: puerto_ssh BETWEEN 1 AND 65535.

| Columna | Tipo SQL declarado | NULL | Clave / referencia |
| --- | --- | --- | --- |
| id_servidor | BIGINT | No | PK |
| nombre | VARCHAR(100) | No | UK |
| descripcion | VARCHAR(500) | Sí | — |
| direccion | VARCHAR(255) | No | — |
| puerto_ssh | INT | No | — |
| usuario_conexion | VARCHAR(100) | No | — |
| sistema_operativo | ENUM('linux','windows_server') | No | — |
| tipo_credencial | ENUM('clave_ssh','agente_ssh') | No | — |
| referencia_credencial | VARCHAR(255) | No | — |
| huella_clave_host | VARCHAR(255) | Sí | — |
| activo | BOOLEAN | No | — |
| creado_en | DATETIME | No | — |
| actualizado_en | DATETIME | No | — |


## roles_permisos

Migración: 0001. 

| Columna | Tipo SQL declarado | NULL | Clave / referencia |
| --- | --- | --- | --- |
| id_rol | BIGINT | No | PK / FK → roles.id_rol |
| id_permiso | BIGINT | No | PK / FK → permisos.id_permiso |


## usuarios_roles

Migración: 0001. 

| Columna | Tipo SQL declarado | NULL | Clave / referencia |
| --- | --- | --- | --- |
| id_usuario | BIGINT | No | PK / FK → usuarios.id_usuario |
| id_rol | BIGINT | No | PK / FK → roles.id_rol |


## servidores_grupos

Migración: 0001. 

| Columna | Tipo SQL declarado | NULL | Clave / referencia |
| --- | --- | --- | --- |
| id_servidor | BIGINT | No | PK / FK → servidores.id_servidor |
| id_grupo | BIGINT | No | PK / FK → grupos_servidores.id_grupo |


## registros_auditoria

Migración: 0001/0008/0011. 

| Columna | Tipo SQL declarado | NULL | Clave / referencia |
| --- | --- | --- | --- |
| id_registro_auditoria | BIGINT | No | PK |
| id_usuario | BIGINT | Sí | FK → usuarios.id_usuario |
| nombre_usuario | VARCHAR(64) | Sí | — |
| accion | VARCHAR(100) | No | — |
| tipo_recurso | ENUM('servidor','grupo','usuario','rol','permiso','asociacion','autenticacion','tarea','aplicacion') | No | — |
| id_recurso | BIGINT | Sí | — |
| resultado | ENUM('exito','denegado','error') | No | — |
| canal | ENUM('api','sistema','telegram','slack') | No | — |
| detalle | TEXT | Sí | — |
| direccion_origen | VARCHAR(45) | Sí | — |
| identificador_solicitud | VARCHAR(36) | Sí | — |
| creado_en | DATETIME | No | — |


## identidades_mensajeria

Migración: 0004. UNIQUE: canal, identificador_externo; id_usuario, canal. 

| Columna | Tipo SQL declarado | NULL | Clave / referencia |
| --- | --- | --- | --- |
| id_identidad_mensajeria | BIGINT | No | PK |
| id_usuario | BIGINT | No | FK → usuarios.id_usuario |
| canal | ENUM('telegram','slack') | No | — |
| identificador_externo | VARCHAR(100) | No | — |
| nombre_externo | VARCHAR(100) | Sí | — |
| activo | BOOLEAN | No | — |
| creado_en | DATETIME | No | — |
| actualizado_en | DATETIME | No | — |


## configuraciones_monitoreo

Migración: 0007. UNIQUE: id_servidor. CHECK: cada umbral IS NULL OR BETWEEN 0 AND 100.

| Columna | Tipo SQL declarado | NULL | Clave / referencia |
| --- | --- | --- | --- |
| id_configuracion_monitoreo | BIGINT | No | PK |
| id_servidor | BIGINT | No | FK / UK → servidores.id_servidor |
| activo | BOOLEAN | No | — |
| umbral_cpu | FLOAT | Sí | — |
| umbral_memoria | FLOAT | Sí | — |
| umbral_disco | FLOAT | Sí | — |
| creado_en | DATETIME | No | — |
| actualizado_en | DATETIME | No | — |


## servicios_criticos_monitoreo

Migración: 0007. UNIQUE: id_configuracion_monitoreo, nombre_servicio. 

| Columna | Tipo SQL declarado | NULL | Clave / referencia |
| --- | --- | --- | --- |
| id_servicio_critico | BIGINT | No | PK |
| id_configuracion_monitoreo | BIGINT | No | FK → configuraciones_monitoreo.id_configuracion_monitoreo |
| nombre_servicio | VARCHAR(128) | No | — |
| activo | BOOLEAN | No | — |
| creado_en | DATETIME | No | — |
| actualizado_en | DATETIME | No | — |


## alertas

Migración: 0007. UNIQUE: clave_activa. 

| Columna | Tipo SQL declarado | NULL | Clave / referencia |
| --- | --- | --- | --- |
| id_alerta | BIGINT | No | PK |
| id_servidor | BIGINT | Sí | FK → servidores.id_servidor |
| nombre_servidor | VARCHAR(100) | No | — |
| tipo | ENUM('servidor_no_disponible','cpu_alta','memoria_alta','disco_alto','servicio_critico_no_activo') | No | — |
| identificador_objetivo | VARCHAR(128) | No | — |
| clave_activa | VARCHAR(64) | Sí | UK |
| estado | ENUM('activa','recuperada') | No | — |
| mensaje_apertura | VARCHAR(500) | No | — |
| mensaje_recuperacion | VARCHAR(500) | Sí | — |
| valor_observado | VARCHAR(100) | Sí | — |
| umbral | FLOAT | Sí | — |
| detectada_en | DATETIME | No | — |
| ultima_observacion_en | DATETIME | No | — |
| recuperada_en | DATETIME | Sí | — |


## suscripciones_alertas

Migración: 0007. UNIQUE: id_identidad_mensajeria. 

| Columna | Tipo SQL declarado | NULL | Clave / referencia |
| --- | --- | --- | --- |
| id_suscripcion_alerta | BIGINT | No | PK |
| id_identidad_mensajeria | BIGINT | No | FK / UK → identidades_mensajeria.id_identidad_mensajeria |
| activo | BOOLEAN | No | — |
| creado_en | DATETIME | No | — |
| actualizado_en | DATETIME | No | — |


## notificaciones_alertas

Migración: 0007. UNIQUE: id_alerta, id_identidad_mensajeria, fase. CHECK: intentos >= 0.

| Columna | Tipo SQL declarado | NULL | Clave / referencia |
| --- | --- | --- | --- |
| id_notificacion_alerta | BIGINT | No | PK |
| id_alerta | BIGINT | No | FK → alertas.id_alerta |
| id_identidad_mensajeria | BIGINT | Sí | FK → identidades_mensajeria.id_identidad_mensajeria |
| canal | ENUM('telegram','slack') | No | — |
| fase | ENUM('apertura','recuperacion') | No | — |
| estado | ENUM('pendiente','enviada','fallida','omitida') | No | — |
| intentos | INT | No | — |
| ultimo_error | TEXT | Sí | — |
| creada_en | DATETIME | No | — |
| ultimo_intento_en | DATETIME | Sí | — |
| enviada_en | DATETIME | Sí | — |


## tareas_programadas

Migración: 0008. CHECK: una_vez con intervalo NULL; intervalo con intervalo_segundos >= 60.

| Columna | Tipo SQL declarado | NULL | Clave / referencia |
| --- | --- | --- | --- |
| id_tarea_programada | BIGINT | No | PK |
| id_usuario_creador | BIGINT | Sí | FK → usuarios.id_usuario |
| nombre_usuario_creador | VARCHAR(64) | No | — |
| nombre | VARCHAR(120) | No | — |
| descripcion | VARCHAR(500) | Sí | — |
| codigo_accion | VARCHAR(100) | No | — |
| parametros | JSON | No | — |
| ids_servidores | JSON | No | — |
| tipo_programacion | ENUM('una_vez','intervalo') | No | — |
| estado | ENUM('activa','cancelada','completada') | No | — |
| programada_inicialmente_para | DATETIME | No | — |
| proxima_ejecucion_en | DATETIME | Sí | — |
| intervalo_segundos | INT | Sí | — |
| confirmacion_otorgada | BOOLEAN | No | — |
| notificar_resultado | BOOLEAN | No | — |
| token_bloqueo | VARCHAR(36) | Sí | — |
| bloqueada_hasta | DATETIME | Sí | — |
| cancelada_en | DATETIME | Sí | — |
| creado_en | DATETIME | No | — |
| actualizado_en | DATETIME | No | — |


## ejecuciones_tareas

Migración: 0008. UNIQUE: id_tarea_programada, programada_para. 

| Columna | Tipo SQL declarado | NULL | Clave / referencia |
| --- | --- | --- | --- |
| id_ejecucion_tarea | BIGINT | No | PK |
| id_tarea_programada | BIGINT | No | FK → tareas_programadas.id_tarea_programada |
| programada_para | DATETIME | No | — |
| iniciada_en | DATETIME | No | — |
| finalizada_en | DATETIME | Sí | — |
| estado | ENUM('en_ejecucion','completada','completada_con_errores','fallida','interrumpida') | No | — |
| resumen_resultado | JSON | Sí | — |
| detalle_error | TEXT | Sí | — |


## notificaciones_tareas

Migración: 0008. UNIQUE: id_ejecucion_tarea, id_identidad_mensajeria. CHECK: intentos >= 0.

| Columna | Tipo SQL declarado | NULL | Clave / referencia |
| --- | --- | --- | --- |
| id_notificacion_tarea | BIGINT | No | PK |
| id_ejecucion_tarea | BIGINT | No | FK → ejecuciones_tareas.id_ejecucion_tarea |
| id_identidad_mensajeria | BIGINT | Sí | FK → identidades_mensajeria.id_identidad_mensajeria |
| canal | ENUM('telegram','slack') | No | — |
| estado | ENUM('pendiente','enviada','fallida') | No | — |
| intentos | INT | No | — |
| ultimo_error | TEXT | Sí | — |
| creada_en | DATETIME | No | — |
| ultimo_intento_en | DATETIME | Sí | — |
| enviada_en | DATETIME | Sí | — |


## rutas_archivos_permitidas

Migración: 0010. UNIQUE: id_servidor, ruta. CHECK: permite_lectura = 1 OR permite_escritura = 1.

| Columna | Tipo SQL declarado | NULL | Clave / referencia |
| --- | --- | --- | --- |
| id_ruta_archivo_permitida | BIGINT | No | PK |
| id_servidor | BIGINT | No | FK → servidores.id_servidor |
| ruta | VARCHAR(1024) | No | — |
| descripcion | VARCHAR(255) | Sí | — |
| permite_lectura | BOOLEAN | No | — |
| permite_escritura | BOOLEAN | No | — |
| activo | BOOLEAN | No | — |
| creado_en | DATETIME | No | — |
| actualizado_en | DATETIME | No | — |


## plantillas_despliegue

Migración: 0011. UNIQUE: nombre. 

| Columna | Tipo SQL declarado | NULL | Clave / referencia |
| --- | --- | --- | --- |
| id_plantilla_despliegue | BIGINT | No | PK |
| nombre | VARCHAR(100) | No | UK |
| descripcion | VARCHAR(500) | Sí | — |
| sistema_operativo | ENUM('linux','windows_server') | No | — |
| tipo | ENUM('archivo_unico') | No | — |
| ruta_destino | VARCHAR(900) | No | — |
| nombre_servicio | VARCHAR(128) | Sí | — |
| activo | BOOLEAN | No | — |
| creado_en | DATETIME | No | — |
| actualizado_en | DATETIME | No | — |


## aplicaciones_administradas

Migración: 0011. UNIQUE: id_servidor, nombre. 

| Columna | Tipo SQL declarado | NULL | Clave / referencia |
| --- | --- | --- | --- |
| id_aplicacion_administrada | BIGINT | No | PK |
| id_servidor | BIGINT | No | FK → servidores.id_servidor |
| id_plantilla_despliegue | BIGINT | No | FK → plantillas_despliegue.id_plantilla_despliegue |
| nombre | VARCHAR(100) | No | — |
| descripcion | VARCHAR(500) | Sí | — |
| version_actual | VARCHAR(64) | Sí | — |
| activo | BOOLEAN | No | — |
| creado_en | DATETIME | No | — |
| actualizado_en | DATETIME | No | — |


## despliegues_aplicaciones

Migración: 0011. 

| Columna | Tipo SQL declarado | NULL | Clave / referencia |
| --- | --- | --- | --- |
| id_despliegue_aplicacion | BIGINT | No | PK |
| id_aplicacion_administrada | BIGINT | No | FK → aplicaciones_administradas.id_aplicacion_administrada |
| id_usuario | BIGINT | Sí | FK → usuarios.id_usuario |
| nombre_usuario | VARCHAR(64) | No | — |
| version | VARCHAR(64) | No | — |
| version_anterior | VARCHAR(64) | Sí | — |
| ruta_artefacto | VARCHAR(1024) | No | — |
| ruta_respaldo | VARCHAR(1024) | Sí | — |
| hash_respaldo_sha256 | VARCHAR(64) | Sí | — |
| hash_sha256 | VARCHAR(64) | Sí | — |
| estado | ENUM('en_progreso','completado','fallido','revertido') | No | — |
| detalle_resultado | TEXT | Sí | — |
| iniciado_en | DATETIME | No | — |
| finalizado_en | DATETIME | Sí | — |
| revertido_en | DATETIME | Sí | — |


## 5.1 Relaciones y cardinalidades

| Tabla hija | Columna | Referencia | ON DELETE | Padre por hijo | Hijos por padre |
| --- | --- | --- | --- | --- | --- |
| roles_permisos | id_rol | roles.id_rol | CASCADE | 1 | 0..N |
| roles_permisos | id_permiso | permisos.id_permiso | CASCADE | 1 | 0..N |
| usuarios_roles | id_usuario | usuarios.id_usuario | CASCADE | 1 | 0..N |
| usuarios_roles | id_rol | roles.id_rol | CASCADE | 1 | 0..N |
| servidores_grupos | id_servidor | servidores.id_servidor | CASCADE | 1 | 0..N |
| servidores_grupos | id_grupo | grupos_servidores.id_grupo | CASCADE | 1 | 0..N |
| registros_auditoria | id_usuario | usuarios.id_usuario | SET NULL | 0..1 | 0..N |
| identidades_mensajeria | id_usuario | usuarios.id_usuario | CASCADE | 1 | 0..N |
| configuraciones_monitoreo | id_servidor | servidores.id_servidor | CASCADE | 1 | 0..1 |
| servicios_criticos_monitoreo | id_configuracion_monitoreo | configuraciones_monitoreo.id_configuracion_monitoreo | CASCADE | 1 | 0..N |
| alertas | id_servidor | servidores.id_servidor | SET NULL | 0..1 | 0..N |
| suscripciones_alertas | id_identidad_mensajeria | identidades_mensajeria.id_identidad_mensajeria | CASCADE | 1 | 0..1 |
| notificaciones_alertas | id_alerta | alertas.id_alerta | CASCADE | 1 | 0..N |
| notificaciones_alertas | id_identidad_mensajeria | identidades_mensajeria.id_identidad_mensajeria | SET NULL | 0..1 | 0..N |
| tareas_programadas | id_usuario_creador | usuarios.id_usuario | SET NULL | 0..1 | 0..N |
| ejecuciones_tareas | id_tarea_programada | tareas_programadas.id_tarea_programada | CASCADE | 1 | 0..N |
| notificaciones_tareas | id_ejecucion_tarea | ejecuciones_tareas.id_ejecucion_tarea | CASCADE | 1 | 0..N |
| notificaciones_tareas | id_identidad_mensajeria | identidades_mensajeria.id_identidad_mensajeria | SET NULL | 0..1 | 0..N |
| rutas_archivos_permitidas | id_servidor | servidores.id_servidor | CASCADE | 1 | 0..N |
| aplicaciones_administradas | id_servidor | servidores.id_servidor | CASCADE | 1 | 0..N |
| aplicaciones_administradas | id_plantilla_despliegue | plantillas_despliegue.id_plantilla_despliegue | RESTRICT | 1 | 0..N |
| despliegues_aplicaciones | id_aplicacion_administrada | aplicaciones_administradas.id_aplicacion_administrada | CASCADE | 1 | 0..N |
| despliegues_aplicaciones | id_usuario | usuarios.id_usuario | SET NULL | 0..1 | 0..N |


La asociación de tareas a servidores usa ids_servidores JSON; el recurso de registros_auditoria usa tipo_recurso/id_recurso sin FK física. Las referencias con SET NULL conservan historial. Las asociaciones puente usan PK compuestas y eliminación en cascada. La tabla aplicaciones_administradas impide eliminar una plantilla referenciada mediante RESTRICT. Los diarios del benchmark se guardan fuera de MariaDB.

# 6. Actores, autorización y comunicaciones

## 6.1 Actores y restricciones

| Actor / rol | Permisos | Responsabilidad/acciones | Restricciones |
| --- | --- | --- | --- |
| administrador | 29 | Gestiona inventario, acceso, auditoría, servicios, usuarios, archivos, despliegues, tareas, monitoreo y acciones avanzadas. | Cada mutación respeta permiso, confirmación, validación y privilegio SSH. /ia requiere rol administrador en cuenta propietaria. |
| operador_inventario | 15 | Consulta y modifica inventario; conexión, diagnóstico, lecturas, consulta de servicios/usuarios/monitoreo/tareas, gestión de tareas, archivos y despliegue. | No administra acceso, no reinicia servidor/servicio, no revierte despliegue ni ejecuta scripts avanzados. Gestionar tareas no concede permisos de la acción programada. |
| auditor | 7 | Consulta inventario, auditoría, monitoreo, tareas, usuarios locales, metadatos de archivos y aplicaciones. | No posee permisos iniciales de escritura, ejecución SSH avanzada ni descarga. |
| Propietario Telegram / IDs adicionales | Cuenta del propietario | Opera desde chat privado; los IDs adicionales configurados resuelven la misma cuenta. | Vínculo activo y permisos de esa cuenta. El contexto registra el remitente; las alertas automáticas se destinan al propietario. |
| Usuario Slack vinculado | Roles de su usuario Hermes | Consulta y opera en mensajes directos mediante /hermes. | Identidad team_id:user_id y vínculo/usuario activos. Confirmaciones contextualizadas. |
| Agente IA | Permisos del propietario | Usa herramientas de sesión local y catálogo; ejecuta script explícito autorizado. | No es rol MariaDB; token efímero, límites de sesión, cuenta SSH y reautorización. Los permisos locales del CLI son una frontera adicional. |
| Monitor / programador | Proceso del sistema | Sondea y persiste alertas; ejecuta tareas con reautorización del creador. | No representa un usuario de mensajería; programador revalida acción y destino; monitor es de lectura. |
| Investigador | Actor del laboratorio | Ejecuta hermes-estudios y analiza JSON/diarios. | Modelo fijo por ensayo, sin intervención durante agente; laboratorio aislado. |


## 6.2 Matriz exacta de permisos iniciales

Las migraciones 0001–0013 siembran las asignaciones siguientes; el permiso efectivo es la unión de roles activos del usuario, no un permiso inferido por pertenencia a grupo de servidores.

| ID | Permiso | administrador | operador_inventario | auditor | Migración |
| --- | --- | --- | --- | --- | --- |
| 1 | consultar_inventario | Sí | Sí | Sí | M01 |
| 2 | gestionar_inventario | Sí | Sí | — | M01 |
| 3 | gestionar_acceso | Sí | — | — | M01 |
| 4 | consultar_auditoria | Sí | — | Sí | M01 |
| 5 | comprobar_conexion | Sí | Sí | — | M02 |
| 6 | ejecutar_acciones_lectura | Sí | Sí | — | M03 |
| 7 | reiniciar_servidor | Sí | — | — | M03 |
| 8 | consultar_diagnostico | Sí | Sí | — | M05 |
| 9 | consultar_servicios | Sí | Sí | — | M06 |
| 10 | gestionar_servicios | Sí | — | — | M06 |
| 11 | consultar_monitoreo | Sí | Sí | Sí | M07 |
| 12 | gestionar_monitoreo | Sí | — | — | M07 |
| 13 | consultar_tareas | Sí | Sí | Sí | M08 |
| 14 | gestionar_tareas | Sí | Sí | — | M08 |
| 15 | consultar_usuarios_sistema | Sí | Sí | Sí | M09 |
| 16 | gestionar_usuarios_sistema | Sí | — | — | M09 |
| 17 | gestionar_usuarios_protegidos | Sí | — | — | M09 |
| 18 | eliminar_usuarios_sistema | Sí | — | — | M09 |
| 19 | consultar_archivos | Sí | Sí | Sí | M10 |
| 20 | descargar_archivos | Sí | Sí | — | M10 |
| 21 | cargar_archivos | Sí | Sí | — | M10 |
| 22 | gestionar_rutas_archivos | Sí | — | — | M10 |
| 23 | consultar_aplicaciones | Sí | Sí | Sí | M11 |
| 24 | gestionar_aplicaciones | Sí | — | — | M11 |
| 25 | desplegar_aplicaciones | Sí | Sí | — | M11 |
| 26 | revertir_despliegues | Sí | — | — | M11 |
| 27 | gestionar_procesos | Sí | — | — | M12 |
| 28 | consultar_registros | Sí | — | — | M12 |
| 29 | ejecutar_comandos_ssh | Sí | — | — | M13 |


## 6.3 Comunicaciones

| Origen | Destino | Protocolo/canal | Puerto | Protección |
| --- | --- | --- | --- | --- |
| Cliente local / CLI HTTP | FastAPI | HTTP Basic local | TCP 8000 inicial | Loopback; Argon2 en servidor; sin TLS propio. |
| Procesos de Hermes | MariaDB | Protocolo MySQL/MariaDB, asyncmy | TCP 3378 host → 3306 contenedor | Bind 127.0.0.1; cuenta de aplicación y contraseña, red bridge. |
| Hermes | VPS-M / VPS-G y destinos inventariados | SSH | servidores.puerto_ssh; 22 inicial | Claves/ssh-agent, known_hosts y huella SHA-256; cifrado SSH. |
| Hermes | Subsistema de archivos remoto | SFTP sobre SSH | Mismo puerto SSH | Raíces autorizadas, límites, verificación canónica. |
| Bot Telegram | Telegram Bot API | HTTPS (polling) | TCP 443 saliente | TLS del proveedor, token, conversación privada e identidad admitida. |
| Bot Slack | Slack API / Socket Mode | HTTPS / WSS | TCP 443 saliente | TLS del proveedor, tokens, identidad equipo:usuario y mensajes directos. |
| CLI IA | SesionHerramientasIA | Socket Unix local | Sin TCP | Token aleatorio 32 bytes (hex 64), archivos/socket 0600, reautorización. |
| CLI IA | Proveedor del modelo | Transporte del CLI (sesión del proveedor) | Según CLI; sin puerto fijo definido en Hermes | Autenticación del CLI; Hermes no aloja los modelos. |
| Navegador | GitHub Pages | HTTPS | 443 | TLS de GitHub Pages; sitio estático, sin acceso a la API de administración. |
| Evaluador experimental | Contenedor Debian | HTTP/HTTPS dentro del espacio de red | Puertos del fixture; no publicados en VPS | nsenter --net, CA/vigencia/dominio, comprobaciones desde controlador. |


## 6.4 Controles por capa

| Capa | Control concreto | Fuente |
| --- | --- | --- |
| Aplicación | Pydantic valida esquemas y parámetros; HTTP Basic verifica Argon2; el limitador local controla rechazos; las dependencias resuelven permisos. | F08; F09; F10 |
| Canales | Telegram: chat privado, ID propietario/delegados y vínculo activo; Slack: mensaje directo e identidad equipo:usuario; desafío efímero de un uso. | F13; F47; F48; F67 |
| Servicios Hermes | Catálogo de acciones y comprobación por operación; servidor activo; control de confirmación, sesión de IA privada y reautorizada. | F11; F16; F17 |
| Transporte e infraestructura | SSH verifica known_hosts y huella; credencial dedicada o ssh-agent; plazos, salida acotada, SFTP validado. | F12; F46 |
| Base de datos | MariaDB con cuenta de aplicación, bind local, volumen, PK/FK/UNIQUE/CHECK y migraciones. Auditoría persistente con resultado e identificador. | F06; F35; M01–M13 |
| Despliegues | Archivo único, hash vigente, respaldo, verificación, restauración ante error capturado y reversión con permiso. | F20; F50 |
| Laboratorio | Contenedor sin red externa, raíz de solo lectura, recursos acotados; evaluación independiente y limpieza. | F24–F28; D05 |


## 6.5 Escenarios de calidad

Cada escenario describe respuesta del contrato y su medida verificable, no una medición nueva.

### Seguridad / confidencialidad

| Elemento | Descripción |
| --- | --- |
| Fuente | Operador sin permiso gestionar_servicios |
| Estímulo | Solicita reiniciar_servicio |
| Entorno | API local; usuario activo con rol operador_inventario inicial |
| Artefacto | autenticacion.py, gestor_acciones.py, registros_auditoria |
| Respuesta | Deniega antes de abrir SSH y registra resultado denegado. |
| Medida de respuesta | HTTP 403, cero invocaciones SSH en solicitud denegada, registro con permiso requerido. |


### Adaptabilidad

| Elemento | Descripción |
| --- | --- |
| Fuente | Administrador autorizado |
| Estímulo | Solicita consultar_servicio para Linux y Windows Server |
| Entorno | Destinos con SO registrado y SSH accesible; aceptación Linux real, contratos Windows |
| Artefacto | acciones/registro.py, adaptadores/linux.py y windows.py |
| Respuesta | El adaptador prepara comando systemctl o PowerShell y normaliza resultado. |
| Medida de respuesta | Mismo esquema de respuesta; una selección de adaptador por SO. La prueba Linux real documentada no certifica Windows. |


### Disponibilidad

| Elemento | Descripción |
| --- | --- |
| Fuente | Motor de monitoreo |
| Estímulo | Detecta un servicio crítico no activo y luego recuperación |
| Entorno | Ciclo habilitado; destinos y suscripción configurados |
| Artefacto | monitoreo/evaluador.py, motor.py, alertas y notificaciones_alertas |
| Respuesta | Persiste episodio activo, deduplica y registra recuperación; prepara notificaciones. |
| Medida de respuesta | Una clave activa por episodio; ciclo inicial de 60 s, hasta 3 intentos de entrega; tiempos configurados, sin SLA medido. |



# 7. Fase 2 — Contenido ejecutivo para GitHub Pages

## Arquitectura del sistema

Hermes 0.14.1 integra Telegram, Slack, una API local FastAPI y el CLI hermes sobre servicios de aplicación compartidos. Los gestores de negocio autorizan operaciones, resuelven el inventario y delegan en adaptadores de Linux y Windows Server. AsyncSSH realiza conexiones verificadas y SFTP transfiere archivos. SQLAlchemy y MariaDB conservan inventario, usuarios, roles, permisos, alertas, tareas, despliegues y auditoría. Los trabajadores de monitoreo y tareas se ejecutan como procesos independientes. El modo /ia integra Codex, Antigravity y Kiro mediante sesiones locales autorizadas.

## Infraestructura y topología

El instalador configura el controlador Linux con Python 3.12, systemd y Docker Compose. MariaDB 11.8.9 utiliza el contenedor hermes-base-datos y el volumen hermes-datos-mariadb, con publicación local 127.0.0.1:3378 hacia 3306; FastAPI utiliza 127.0.0.1:8000 en la configuración inicial. La validación documentada del 2 de diciembre acredita SSH y operaciones administrativas sobre VPS-M (MAYRA) y VPS-G (GABRIELA), ambos Linux. F-01 registra los casos 1–3 sobre esos dos VPS y los casos 4–24 en un laboratorio local de contenedores Debian. Los adaptadores Windows Server forman parte del código; la aceptación remota acreditada corresponde a Linux.

## Seguridad implementada

Hermes aplica control de acceso basado en roles con 29 permisos iniciales y autorización por acción. La API local utiliza HTTP Basic con verificación Argon2. Telegram restringe conversaciones privadas e identifica al propietario y los IDs adicionales configurados; Slack vincula equipo y usuario. Las operaciones sensibles requieren confirmación. SSH verifica known_hosts y la huella SHA-256 del servidor antes de ejecutar, mientras SFTP restringe rutas permitidas. MariaDB conserva auditorías, relaciones y restricciones de integridad; las claves y tokens permanecen en la configuración privada. El despliegue de archivo único verifica SHA-256 y restaura ante fallos capturados.

## Alcance técnico y evaluación

Hermes dispone de operación manual y asistida, monitoreo, recuperación de despliegues y comunicación de errores. La evaluación experimental usa un perfil por ensayo y verifica funcionalidad, seguridad y estabilidad de forma independiente tras la intervención. F-01 v2.0 registra 484 resultados de 486 planificados, correspondientes a 24 casos y seis perfiles Codex/Antigravity; 431 éxitos autónomos, 10 fracasos, 29 solicitudes de ayuda, 12 errores técnicos y dos cancelaciones. Esta evaluación no representa una cadena de sustitución automática de agentes ni garantiza continuidad ante todos los tipos de fallo.


# 8. Fase 3 — Contenido de las diapositivas de Ahmed

La numeración corresponde a la presentación de 14 diapositivas D06. El archivo de presentación contiene únicamente las cuatro láminas de la asignación.

## Diapositiva 06. Arquitectura de la solución

**Servicios de aplicación compartidos · arquitectura modular con adaptadores**

- **Canales:** Telegram · Slack · CLI hermes · FastAPI local.
- **Núcleo Hermes:** Gestores de inventario, acciones, acceso, monitoreo y tareas.
- **Persistencia:** MariaDB 11.8.9 · SQLAlchemy · Alembic 0013.
- **Ejecución:** Adaptadores Linux/Windows Server → AsyncSSH/SFTP.
- **IA:** /ia: Codex, Antigravity y Kiro; sesión efímera.

**Flujo / mensaje de cierre:** Operador → Canal → Servicios Hermes → autorización y validación → adaptador → SSH → VPS-M / VPS-G. MariaDB apoya identidad, inventario y auditoría.

**Nota para exposición:** Hermes no es un microservicio externo: es el núcleo Python. Bots y trabajadores importan servicios comunes; la API no es un salto obligatorio. El sitio público es estático.

Fuentes: F03; F04; F17; D03; D06.

## Diapositiva 07. Seguridad y controles

**Identidad, autorización, transporte y evidencia**

- **RBAC inicial:** 3 roles · 29 permisos: administrador 29, operador_inventario 15, auditor 7.
- **Identidad:** HTTP Basic local + Argon2; Telegram ID propietario/delegados; Slack equipo:usuario.
- **Transporte:** SSH por clave/ssh-agent + known_hosts + SHA-256; HTTPS/WSS saliente.
- **Cambios:** Permiso por acción; confirmación sensible; SFTP con raíces permitidas.
- **Datos:** Auditoría persistente; claves referenciadas; MariaDB en loopback.

**Flujo / mensaje de cierre:** Autenticación → permiso → validación → confirmación → SSH → auditoría.

**Nota para exposición:** El permiso de Hermes no aumenta privilegios del usuario SSH. Los IDs adicionales Telegram usan la misma cuenta del propietario; su ID real distingue el origen. Los canales descritos son los implementados.

Fuentes: M01–M13; F08; F12; F67; D03.

## Diapositiva 08. Topología y características técnicas

**Dos VPS Linux con aceptación documentada + laboratorio local**

- **Controlador:** Linux + Python 3.12 + systemd; API 127.0.0.1:8000 inicial.
- **Datos:** hermes-base-datos · MariaDB 11.8.9 · 3378 local → 3306.
- **VPS-M / MAYRA:** Linux; SSH real; WEB-01 a WEB-03.
- **VPS-G / GABRIELA:** Linux; SSH real; WEB-01 a WEB-03.
- **Laboratorio local:** Casos 4–24; Debian, Nginx, Python, SQLite; 1 CPU / 512 MiB por contenedor de referencia.

**Flujo / mensaje de cierre:** Controlador Hermes → SSH/SFTP (puerto inventario; 22 inicial) → VPS-M / VPS-G. Telegram HTTPS y Slack HTTPS/WSS 443 salientes; BD local.

**Nota para exposición:** Las cifras de CPU y memoria son límites del contenedor experimental, no del host VPS. La identificación física del controlador, IP, vCPU/RAM/disco reales y estado de unidades no se acreditan con las fuentes compartidas.

Fuentes: F06; F07; F22; F23; D02–D05.

## Diapositiva 12. Alcance y límites técnicos

**Qué acredita la evidencia y qué queda fuera del ensayo**

- **Incluye:** Linux: 32 comprobaciones reales sobre VPS-M y VPS-G, 02/12; diagnóstico, procesos/red, cuentas, archivos y servicio temporal.
- **Compatibilidad:** Windows Server: adaptador PowerShell/OpenSSH y contratos locales; aceptación remota acreditada solo Linux.
- **Restricciones:** SSH verificado; permisos remotos; API/BD en loopback; SFTP en raíces; despliegue archivo único.
- **Exclusiones:** Ensayo 02/12: reinicio de servidor, firewall/SSH, actualización global y producción; benchmark: hardware/kernel/red host fuera del alcance.
- **Evaluación IA:** F-01: 24 casos, 6 perfiles, 484 resultados; un participante por ensayo; estabilidad final no implica persistencia tras reinicio.

**Flujo / mensaje de cierre:** La validación documentada delimita el alcance. No equivale a certificación de producción, alta disponibilidad ni conmutación automática de modelos.

**Nota para exposición:** La corrida local del 10/12 (f9f5b88) registra 487/491 unitarias y 5/26 integraciones aprobadas, 2 omitidas y 19 bloqueadas. El ensayo de diciembre 2 y F-01 son líneas diferentes; no sumar sus cifras.

Fuentes: F21; F22; F24; F25; D04; D05.


# 9. Fuentes y control de versiones

El código de referencia se fija a la revisión e8b7dba9c027d88f9d84c71a9864843237429c8b. Los documentos D01, D02, D09–D12 conservan contexto histórico; D03, D04, D05 y la revisión actual del código delimitan arquitectura y evidencia. Las configuraciones privadas, resultados JSON originales, IP y topología física no aparecen en los documentos consultados. No se atribuyen a la versión actual resultados de otras revisiones.

## 9.1 Repositorio

- F01: [README.md](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/README.md)
- F02: [pyproject.toml](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/pyproject.toml)
- F03: [documentacion/arquitectura.md](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/documentacion/arquitectura.md)
- F04: [aplicacion/principal.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/principal.py)
- F05: [aplicacion/configuracion.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/configuracion.py)
- F06: [infraestructura/compose.yaml](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/infraestructura/compose.yaml)
- F07: [infraestructura/instalar_local.sh](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/infraestructura/instalar_local.sh)
- F08: [aplicacion/seguridad/autenticacion.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/seguridad/autenticacion.py)
- F09: [aplicacion/seguridad/limite_autenticacion.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/seguridad/limite_autenticacion.py)
- F10: [aplicacion/acciones/registro.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/acciones/registro.py)
- F11: [aplicacion/servicios/gestor_acciones.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/servicios/gestor_acciones.py)
- F12: [aplicacion/conexiones/transporte_ssh.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/conexiones/transporte_ssh.py)
- F13: [aplicacion/servicios/gestor_mensajeria.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/servicios/gestor_mensajeria.py)
- F14: [aplicacion/interfaces/telegram/ia.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/interfaces/telegram/ia.py)
- F15: [aplicacion/servicios/ia_local.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/servicios/ia_local.py)
- F16: [aplicacion/servicios/sesion_ia.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/servicios/sesion_ia.py)
- F17: [documentacion/herramientas_ia.md](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/documentacion/herramientas_ia.md)
- F18: [aplicacion/recursos/sistema_ia.md](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/recursos/sistema_ia.md)
- F19: [aplicacion/monitoreo/motor.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/monitoreo/motor.py)
- F20: [aplicacion/servicios/gestor_despliegues.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/servicios/gestor_despliegues.py)
- F21: [documentacion/auditoria_hitos_1_14.md](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/documentacion/auditoria_hitos_1_14.md)
- F22: [documentacion/validacion_ia_ssh_2026_12_02.md](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/documentacion/validacion_ia_ssh_2026_12_02.md)
- F23: [documentacion/preparacion_experimentos_2026_12_07.md](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/documentacion/preparacion_experimentos_2026_12_07.md)
- F24: [documentacion/supervision_experimentos.md](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/documentacion/supervision_experimentos.md)
- F25: [aplicacion/servicios/estudios/ejecucion.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/servicios/estudios/ejecucion.py)
- F26: [aplicacion/servicios/estudios/agente.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/servicios/estudios/agente.py)
- F27: [infraestructura/estudio_32_investigacion.json](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/infraestructura/estudio_32_investigacion.json)
- F28: [documentacion/estudios_32.md](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/documentacion/estudios_32.md)
- F29: [index.html](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/index.html)
- F30: [aplicacion/modelos/acceso.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/modelos/acceso.py)
- F31: [aplicacion/modelos/asociaciones.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/modelos/asociaciones.py)
- F32: [aplicacion/modelos/servidor.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/modelos/servidor.py)
- F33: [aplicacion/modelos/grupo_servidor.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/modelos/grupo_servidor.py)
- F34: [aplicacion/modelos/identidad_mensajeria.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/modelos/identidad_mensajeria.py)
- F35: [aplicacion/modelos/registro_auditoria.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/modelos/registro_auditoria.py)
- F36: [aplicacion/modelos/ruta_archivo_permitida.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/modelos/ruta_archivo_permitida.py)
- F37: [aplicacion/modelos/monitoreo.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/modelos/monitoreo.py)
- F38: [aplicacion/modelos/tarea_programada.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/modelos/tarea_programada.py)
- F39: [aplicacion/modelos/despliegue.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/modelos/despliegue.py)
- F40: [aplicacion/modelos/enumeraciones.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/modelos/enumeraciones.py)
- F41: [documentacion/archivos.md](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/documentacion/archivos.md)
- F42: [documentacion/tareas_programadas.md](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/documentacion/tareas_programadas.md)
- F43: [documentacion/operaciones_multiples.md](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/documentacion/operaciones_multiples.md)
- F44: [documentacion/usuarios_sistema.md](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/documentacion/usuarios_sistema.md)
- F45: [documentacion/inventario_y_seguridad.md](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/documentacion/inventario_y_seguridad.md)
- F46: [documentacion/conexiones_ssh.md](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/documentacion/conexiones_ssh.md)
- F47: [documentacion/slack.md](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/documentacion/slack.md)
- F48: [documentacion/telegram.md](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/documentacion/telegram.md)
- F49: [documentacion/monitoreo_automatico.md](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/documentacion/monitoreo_automatico.md)
- F50: [documentacion/despliegues.md](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/documentacion/despliegues.md)
- F51: [pruebas/unitarias/test_estudios.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/pruebas/unitarias/test_estudios.py)
- F52: [aplicacion/servicios/gestor_acceso.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/servicios/gestor_acceso.py)
- F53: [aplicacion/servicios/estudios/informes.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/servicios/estudios/informes.py)
- M01: [migraciones/versiones/0001_inventario_y_seguridad.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/migraciones/versiones/0001_inventario_y_seguridad.py)
- M02: [migraciones/versiones/0002_permiso_comprobar_conexion.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/migraciones/versiones/0002_permiso_comprobar_conexion.py)
- M03: [migraciones/versiones/0003_permisos_motor_acciones.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/migraciones/versiones/0003_permisos_motor_acciones.py)
- M04: [migraciones/versiones/0004_identidades_mensajeria.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/migraciones/versiones/0004_identidades_mensajeria.py)
- M05: [migraciones/versiones/0005_permiso_diagnostico.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/migraciones/versiones/0005_permiso_diagnostico.py)
- M06: [migraciones/versiones/0006_permisos_servicios.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/migraciones/versiones/0006_permisos_servicios.py)
- M07: [migraciones/versiones/0007_monitoreo_y_alertas.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/migraciones/versiones/0007_monitoreo_y_alertas.py)
- M08: [migraciones/versiones/0008_tareas_programadas.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/migraciones/versiones/0008_tareas_programadas.py)
- M09: [migraciones/versiones/0009_usuarios_sistema.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/migraciones/versiones/0009_usuarios_sistema.py)
- M10: [migraciones/versiones/0010_transferencia_archivos.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/migraciones/versiones/0010_transferencia_archivos.py)
- M11: [migraciones/versiones/0011_despliegues_aplicaciones.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/migraciones/versiones/0011_despliegues_aplicaciones.py)
- M12: [migraciones/versiones/0012_operaciones_agentes.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/migraciones/versiones/0012_operaciones_agentes.py)
- M13: [migraciones/versiones/0013_comandos_ssh_ia.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/migraciones/versiones/0013_comandos_ssh_ia.py)
- F67: [aplicacion/servicios/gestor_telegram.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/servicios/gestor_telegram.py)
- F68: [documentacion/campana_segundo_plano.md](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/documentacion/campana_segundo_plano.md)
- F69: [index.html](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/index.html)
- F70: [aplicacion/rutas/auditoria.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/rutas/auditoria.py)
- F71: [aplicacion/servicios/consulta_auditoria.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/servicios/consulta_auditoria.py)
- F72: [aplicacion/servicios/gestor_identidades_mensajeria.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/servicios/gestor_identidades_mensajeria.py)
- F73: [aplicacion/servicios/auditoria.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/servicios/auditoria.py)
- F74: [aplicacion/modelos/base.py](https://github.com/CarlosAyala1989/herness-proyecto-seguridad/blob/e8b7dba9c027d88f9d84c71a9864843237429c8b/aplicacion/modelos/base.py)

## 9.2 Documentos del equipo y del curso

- D01: [Unidad I: U_I_Hermes_articulo_revision.docx](https://drive.google.com/open?id=1FE1srOwN0M3AbT1-gMzAhAjCGZj4gx9P).
- D02: [Unidad II: HERMES_II_UNIDAD_DISENO_SOLUCION_TECNOLOGICA.docx](https://drive.google.com/open?id=1EPIhrQRMjl1ou3NiXUxbWoFGzGBsDQc-).
- D03: [Unidad III: Guia_Tecnica_Hermes.docx](https://drive.google.com/open?id=1jEEIAc6wVSAux35T7GkkqOueKzbRKH6y).
- D04: [Unidad III: Plan_de_Pruebas.docx, ejecución local f9f5b88](https://drive.google.com/open?id=1AlQGGZ38O45bD6dzV_4Ue7PMtctw_gfJ).
- D05: [Ficha_Metodologia_Metricas.docx, F-01 v2.0, 10/12/2026](https://drive.google.com/open?id=1dtt9MC1pZNXEtCz-6qRm0xJvLdDimJRh).
- D06: [Resiliencia agéntica en la administración remota de infraestructura TIC.pptx (14 diapositivas)](https://drive.google.com/open?id=1CPPyRoW1GUgFUCASjx9ZVTMjfhZfU_wz).
- D07: [Modelo - Proyecto Del Curso.pdf](https://drive.google.com/open?id=1Y_tZSivBle4P67qvbKtbLz_UAIVzW5TF).
- D08: [Requisitos a enviar según el aula virtual.txt](https://drive.google.com/open?id=1GnfmkElZKudUmivWZpbQ2B5jc91sKwld).
- D09: [Ficha_Observacion_Hermes_ (instrumento de operaciones SSH/Telegram/Slack)](https://drive.google.com/open?id=1xRp7uhj2qSiWG3etJ5KghirIdD3zbMUI).
- D10: [Evaluacion_Resultados_Proyecto_Hermes.pdf (propuesta comparativa)](https://drive.google.com/open?id=1L7LHOMX15RjZ-3Z4qkkBX4B-lPbhj_OW).
- D11: [Hermes_diapositivas_v3.pptx (Unidad I)](https://drive.google.com/open?id=1ttI_jBNbnyagittCU_sgLKcgv8aiPZ4E).
- D12: [Documento sin título (guion de exposición previo)](https://drive.google.com/open?id=1EzBWLg6qdKN_pyOU6Rch48CyHT23sQCWwFwkozYpNPQ).
