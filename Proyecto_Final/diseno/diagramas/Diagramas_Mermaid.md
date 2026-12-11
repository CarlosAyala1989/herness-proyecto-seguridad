# Diagramas técnicos Mermaid — Hermes 0.14.1

Línea base: `e8b7dba9c027d88f9d84c71a9864843237429c8b`.

## Figura 01. Componentes y paquetes

```mermaid
flowchart TB
  subgraph canales[Interfaces de entrada]
    T[Telegram: interfaces/telegram]
    SL[Slack: interfaces/slack]
    C[CLI hermes: comandos/hermes.py]
    H[FastAPI: principal.py y rutas]
  end
  subgraph nucleo[Hermes 0.14.1 - servicios de aplicación]
    G[gestor_mensajeria y gestores de negocio]
    ACL[seguridad/autenticacion.py]
    R[acciones/registro.py y esquemas]
    A[gestor_acciones y gestor_acciones_multiples]
    M[monitoreo/motor.py]
    TA[tareas/motor.py]
    I[ia_local.py y sesion_ia.py]
    D[base_datos.py y modelos SQLAlchemy]
    AUD[servicios/auditoria.py]
    AD[adaptadores/linux.py y windows.py]
    SSH[conexiones/transporte_ssh.py - AsyncSSH]
  end
  DB[(MariaDB 11.8.9)]
  REM[Servidores registrados]
  IA[Codex CLI / Antigravity CLI / Kiro CLI]
  WEB[GitHub Pages: index.html y estilos.css]
  VIS[Visitante web]
  T --> G
  SL --> G
  C --> H
  H --> G
  H --> A
  G --> A
  G --> ACL
  A --> ACL
  A --> R
  A --> AD
  G --> D
  ACL --> D
  A --> AUD --> D
  M --> D
  M --> AD
  TA --> A
  T --> I
  I <--> IA
  I --> G
  AD --> SSH --> REM
  D --> DB
  VIS --> WEB
```

Los canales importan los mismos servicios de aplicación; FastAPI expone rutas HTTP y no actúa como salto obligatorio para los bots o trabajadores. El CLI dispone de cliente HTTP y modo de sesión IA local. Los adaptadores traducen contratos a comandos de sistema y AsyncSSH verifica y transporta la operación. SQLAlchemy/asyncmy conectan con MariaDB; Pydantic valida contratos y Alembic versiona el esquema. La web estática representa documentación pública y no llama al plano administrativo.

## Figura 02. Despliegue y topología documentada

```mermaid
flowchart LR
  subgraph clientes[Clientes de operación]
    U[Operador: cliente Telegram o Slack]
    L[Operador local: CLI o cliente HTTP]
  end
  TG[Telegram Bot API]
  SL[Slack API / Socket Mode]
  AI[Proveedores IA]
  subgraph control[Host controlador Linux - configuración de instalación]
    API[hermes-api.service: 127.0.0.1:8000]
    BOT[hermes-telegram.service / hermes-slack.service]
    JOB[hermes-monitoreo.service / hermes-tareas.service]
    CL[CLI de IA y socket Unix]
    subgraph docker[Docker - hermes-red]
      DB[(hermes-base-datos:3306)]
      VOL[(hermes-datos-mariadb)]
      DB --- VOL
    end
    API -->|TCP loopback 3378| DB
    BOT -->|TCP loopback 3378| DB
    JOB -->|TCP loopback 3378| DB
    BOT <--> CL
  end
  M[VPS-M / MAYRA - Linux]
  G[VPS-G / GABRIELA - Linux]
  U --> TG
  U --> SL
  L -->|HTTP local 8000| API
  BOT -->|HTTPS saliente 443| TG
  BOT -->|HTTPS / WSS saliente 443| SL
  CL -->|Conexión del proveedor| AI
  API -->|SSH/SFTP puerto inventario| M
  API -->|SSH/SFTP puerto inventario| G
  BOT -->|SSH/SFTP puerto inventario| M
  BOT -->|SSH/SFTP puerto inventario| G
  JOB -->|SSH puerto inventario| M
  JOB -->|SSH puerto inventario| G
  subgraph prueba[Entornos de evaluación F-01]
    LAB[Contenedores Debian: Nginx, Python, SQLite]
  end
  M -. casos 1-3 .-> LAB
  G -. casos 1-3 .-> LAB
  LOCAL[Laboratorio local] -. casos 4-24 .-> LAB
```

La vista física distingue la configuración de instalación definida por systemd y Compose de los destinos Linux acreditados en la validación del 2/12/2026. MariaDB se publica desde 127.0.0.1:3378 al puerto 3306 del contenedor; 8000 y 3378 son valores iniciales y el puerto remoto se obtiene de servidores.puerto_ssh (22 inicial). Las líneas de mensajería representan canales implementados, no una captura de servicios activos. El esquema no asigna el controlador a VPS-M ni VPS-G: el nombre del host controlador, IP, recursos físicos y puertos efectivos no constan en las fuentes de ejecución disponibles. F-01 distingue laboratorio remoto y local.

## Figura 03. Datos: acceso e inventario

```mermaid
erDiagram
  roles ||--o{ roles_permisos : "id_rol"
  permisos ||--o{ roles_permisos : "id_permiso"
  usuarios ||--o{ usuarios_roles : "id_usuario"
  roles ||--o{ usuarios_roles : "id_rol"
  servidores ||--o{ servidores_grupos : "id_servidor"
  grupos_servidores ||--o{ servidores_grupos : "id_grupo"
  usuarios |o..o{ registros_auditoria : "id_usuario"
  usuarios ||..o{ identidades_mensajeria : "id_usuario"
  permisos {
    BIGINT id_permiso PK "NOT NULL"
    VARCHAR(100) codigo UK "NOT NULL"
    VARCHAR(255) descripcion "NOT NULL"
  }
  roles {
    BIGINT id_rol PK "NOT NULL"
    VARCHAR(100) nombre UK "NOT NULL"
    VARCHAR(255) descripcion "NOT NULL"
    BOOLEAN es_sistema "NOT NULL"
  }
  usuarios {
    BIGINT id_usuario PK "NOT NULL"
    VARCHAR(64) nombre_usuario UK "NOT NULL"
    VARCHAR(120) nombre_mostrar "NOT NULL"
    VARCHAR(255) hash_contrasena "NOT NULL"
    BOOLEAN activo "NOT NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
  grupos_servidores {
    BIGINT id_grupo PK "NOT NULL"
    VARCHAR(100) nombre UK "NOT NULL"
    VARCHAR(500) descripcion "NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
  servidores {
    BIGINT id_servidor PK "NOT NULL"
    VARCHAR(100) nombre UK "NOT NULL"
    VARCHAR(500) descripcion "NULL"
    VARCHAR(255) direccion "NOT NULL"
    INT puerto_ssh "NOT NULL"
    VARCHAR(100) usuario_conexion "NOT NULL"
    ENUM sistema_operativo "NOT NULL; linux,windows_server"
    ENUM tipo_credencial "NOT NULL; clave_ssh,agente_ssh"
    VARCHAR(255) referencia_credencial "NOT NULL"
    VARCHAR(255) huella_clave_host "NULL"
    BOOLEAN activo "NOT NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
  roles_permisos {
    BIGINT id_rol PK, FK "NOT NULL"
    BIGINT id_permiso PK, FK "NOT NULL"
  }
  usuarios_roles {
    BIGINT id_usuario PK, FK "NOT NULL"
    BIGINT id_rol PK, FK "NOT NULL"
  }
  servidores_grupos {
    BIGINT id_servidor PK, FK "NOT NULL"
    BIGINT id_grupo PK, FK "NOT NULL"
  }
  registros_auditoria {
    BIGINT id_registro_auditoria PK "NOT NULL"
    BIGINT id_usuario FK "NULL"
    VARCHAR(64) nombre_usuario "NULL"
    VARCHAR(100) accion "NOT NULL"
    ENUM tipo_recurso "NOT NULL; servidor,grupo,usuario,rol,permiso,asociacion,autenticacion,tarea,aplicacion"
    BIGINT id_recurso "NULL"
    ENUM resultado "NOT NULL; exito,denegado,error"
    ENUM canal "NOT NULL; api,sistema,telegram,slack"
    TEXT detalle "NULL"
    VARCHAR(45) direccion_origen "NULL"
    VARCHAR(36) identificador_solicitud "NULL"
    DATETIME creado_en "NOT NULL"
  }
  identidades_mensajeria {
    BIGINT id_identidad_mensajeria PK "NOT NULL"
    BIGINT id_usuario FK "NOT NULL"
    ENUM canal "NOT NULL; telegram,slack"
    VARCHAR(100) identificador_externo "NOT NULL"
    VARCHAR(100) nombre_externo "NULL"
    BOOLEAN activo "NOT NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
```

La vista identifica diez tablas: usuarios, roles, permisos, sus tres asociaciones de inventario/acceso, grupos_servidores, servidores, identidades_mensajeria y registros_auditoria. La tabla de auditoría referencia opcionalmente al usuario; id_recurso es un identificador polimórfico sin FK física. Las relaciones N:M se materializan en tablas puente de PK compuesta. El diccionario complementario enumera los valores ENUM y las restricciones.

## Figura 04. Datos: monitoreo, tareas y despliegues

```mermaid
erDiagram
  usuarios ||..o{ identidades_mensajeria : "id_usuario"
  servidores ||..o| configuraciones_monitoreo : "id_servidor"
  configuraciones_monitoreo ||..o{ servicios_criticos_monitoreo : "id_configuracion_monitoreo"
  servidores |o..o{ alertas : "id_servidor"
  identidades_mensajeria ||..o| suscripciones_alertas : "id_identidad_mensajeria"
  alertas ||..o{ notificaciones_alertas : "id_alerta"
  identidades_mensajeria |o..o{ notificaciones_alertas : "id_identidad_mensajeria"
  usuarios |o..o{ tareas_programadas : "id_usuario_creador"
  tareas_programadas ||..o{ ejecuciones_tareas : "id_tarea_programada"
  ejecuciones_tareas ||..o{ notificaciones_tareas : "id_ejecucion_tarea"
  identidades_mensajeria |o..o{ notificaciones_tareas : "id_identidad_mensajeria"
  servidores ||..o{ rutas_archivos_permitidas : "id_servidor"
  servidores ||..o{ aplicaciones_administradas : "id_servidor"
  plantillas_despliegue ||..o{ aplicaciones_administradas : "id_plantilla_despliegue"
  aplicaciones_administradas ||..o{ despliegues_aplicaciones : "id_aplicacion_administrada"
  usuarios |o..o{ despliegues_aplicaciones : "id_usuario"
  configuraciones_monitoreo {
    BIGINT id_configuracion_monitoreo PK "NOT NULL"
    BIGINT id_servidor FK, UK "NOT NULL"
    BOOLEAN activo "NOT NULL"
    FLOAT umbral_cpu "NULL"
    FLOAT umbral_memoria "NULL"
    FLOAT umbral_disco "NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
  servicios_criticos_monitoreo {
    BIGINT id_servicio_critico PK "NOT NULL"
    BIGINT id_configuracion_monitoreo FK "NOT NULL"
    VARCHAR(128) nombre_servicio "NOT NULL"
    BOOLEAN activo "NOT NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
  alertas {
    BIGINT id_alerta PK "NOT NULL"
    BIGINT id_servidor FK "NULL"
    VARCHAR(100) nombre_servidor "NOT NULL"
    ENUM tipo "NOT NULL; servidor_no_disponible,cpu_alta,memoria_alta,disco_alto,servicio_critico_no_activo"
    VARCHAR(128) identificador_objetivo "NOT NULL"
    VARCHAR(64) clave_activa UK "NULL"
    ENUM estado "NOT NULL; activa,recuperada"
    VARCHAR(500) mensaje_apertura "NOT NULL"
    VARCHAR(500) mensaje_recuperacion "NULL"
    VARCHAR(100) valor_observado "NULL"
    FLOAT umbral "NULL"
    DATETIME detectada_en "NOT NULL"
    DATETIME ultima_observacion_en "NOT NULL"
    DATETIME recuperada_en "NULL"
  }
  suscripciones_alertas {
    BIGINT id_suscripcion_alerta PK "NOT NULL"
    BIGINT id_identidad_mensajeria FK, UK "NOT NULL"
    BOOLEAN activo "NOT NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
  notificaciones_alertas {
    BIGINT id_notificacion_alerta PK "NOT NULL"
    BIGINT id_alerta FK "NOT NULL"
    BIGINT id_identidad_mensajeria FK "NULL"
    ENUM canal "NOT NULL; telegram,slack"
    ENUM fase "NOT NULL; apertura,recuperacion"
    ENUM estado "NOT NULL; pendiente,enviada,fallida,omitida"
    INT intentos "NOT NULL"
    TEXT ultimo_error "NULL"
    DATETIME creada_en "NOT NULL"
    DATETIME ultimo_intento_en "NULL"
    DATETIME enviada_en "NULL"
  }
  tareas_programadas {
    BIGINT id_tarea_programada PK "NOT NULL"
    BIGINT id_usuario_creador FK "NULL"
    VARCHAR(64) nombre_usuario_creador "NOT NULL"
    VARCHAR(120) nombre "NOT NULL"
    VARCHAR(500) descripcion "NULL"
    VARCHAR(100) codigo_accion "NOT NULL"
    JSON parametros "NOT NULL"
    JSON ids_servidores "NOT NULL"
    ENUM tipo_programacion "NOT NULL; una_vez,intervalo"
    ENUM estado "NOT NULL; activa,cancelada,completada"
    DATETIME programada_inicialmente_para "NOT NULL"
    DATETIME proxima_ejecucion_en "NULL"
    INT intervalo_segundos "NULL"
    BOOLEAN confirmacion_otorgada "NOT NULL"
    BOOLEAN notificar_resultado "NOT NULL"
    VARCHAR(36) token_bloqueo "NULL"
    DATETIME bloqueada_hasta "NULL"
    DATETIME cancelada_en "NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
  ejecuciones_tareas {
    BIGINT id_ejecucion_tarea PK "NOT NULL"
    BIGINT id_tarea_programada FK "NOT NULL"
    DATETIME programada_para "NOT NULL"
    DATETIME iniciada_en "NOT NULL"
    DATETIME finalizada_en "NULL"
    ENUM estado "NOT NULL; en_ejecucion,completada,completada_con_errores,fallida,interrumpida"
    JSON resumen_resultado "NULL"
    TEXT detalle_error "NULL"
  }
  notificaciones_tareas {
    BIGINT id_notificacion_tarea PK "NOT NULL"
    BIGINT id_ejecucion_tarea FK "NOT NULL"
    BIGINT id_identidad_mensajeria FK "NULL"
    ENUM canal "NOT NULL; telegram,slack"
    ENUM estado "NOT NULL; pendiente,enviada,fallida"
    INT intentos "NOT NULL"
    TEXT ultimo_error "NULL"
    DATETIME creada_en "NOT NULL"
    DATETIME ultimo_intento_en "NULL"
    DATETIME enviada_en "NULL"
  }
  rutas_archivos_permitidas {
    BIGINT id_ruta_archivo_permitida PK "NOT NULL"
    BIGINT id_servidor FK "NOT NULL"
    VARCHAR(1024) ruta "NOT NULL"
    VARCHAR(255) descripcion "NULL"
    BOOLEAN permite_lectura "NOT NULL"
    BOOLEAN permite_escritura "NOT NULL"
    BOOLEAN activo "NOT NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
  plantillas_despliegue {
    BIGINT id_plantilla_despliegue PK "NOT NULL"
    VARCHAR(100) nombre UK "NOT NULL"
    VARCHAR(500) descripcion "NULL"
    ENUM sistema_operativo "NOT NULL; linux,windows_server"
    ENUM tipo "NOT NULL; archivo_unico"
    VARCHAR(900) ruta_destino "NOT NULL"
    VARCHAR(128) nombre_servicio "NULL"
    BOOLEAN activo "NOT NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
  aplicaciones_administradas {
    BIGINT id_aplicacion_administrada PK "NOT NULL"
    BIGINT id_servidor FK "NOT NULL"
    BIGINT id_plantilla_despliegue FK "NOT NULL"
    VARCHAR(100) nombre "NOT NULL"
    VARCHAR(500) descripcion "NULL"
    VARCHAR(64) version_actual "NULL"
    BOOLEAN activo "NOT NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
  despliegues_aplicaciones {
    BIGINT id_despliegue_aplicacion PK "NOT NULL"
    BIGINT id_aplicacion_administrada FK "NOT NULL"
    BIGINT id_usuario FK "NULL"
    VARCHAR(64) nombre_usuario "NOT NULL"
    VARCHAR(64) version "NOT NULL"
    VARCHAR(64) version_anterior "NULL"
    VARCHAR(1024) ruta_artefacto "NOT NULL"
    VARCHAR(1024) ruta_respaldo "NULL"
    VARCHAR(64) hash_respaldo_sha256 "NULL"
    VARCHAR(64) hash_sha256 "NULL"
    ENUM estado "NOT NULL; en_progreso,completado,fallido,revertido"
    TEXT detalle_resultado "NULL"
    DATETIME iniciado_en "NOT NULL"
    DATETIME finalizado_en "NULL"
    DATETIME revertido_en "NULL"
  }
  servidores {
    BIGINT id_servidor PK "NOT NULL"
    VARCHAR(100) nombre UK "NOT NULL"
    VARCHAR(500) descripcion "NULL"
    VARCHAR(255) direccion "NOT NULL"
    INT puerto_ssh "NOT NULL"
    VARCHAR(100) usuario_conexion "NOT NULL"
    ENUM sistema_operativo "NOT NULL; linux,windows_server"
    ENUM tipo_credencial "NOT NULL; clave_ssh,agente_ssh"
    VARCHAR(255) referencia_credencial "NOT NULL"
    VARCHAR(255) huella_clave_host "NULL"
    BOOLEAN activo "NOT NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
  usuarios {
    BIGINT id_usuario PK "NOT NULL"
    VARCHAR(64) nombre_usuario UK "NOT NULL"
    VARCHAR(120) nombre_mostrar "NOT NULL"
    VARCHAR(255) hash_contrasena "NOT NULL"
    BOOLEAN activo "NOT NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
  identidades_mensajeria {
    BIGINT id_identidad_mensajeria PK "NOT NULL"
    BIGINT id_usuario FK "NOT NULL"
    ENUM canal "NOT NULL; telegram,slack"
    VARCHAR(100) identificador_externo "NOT NULL"
    VARCHAR(100) nombre_externo "NULL"
    BOOLEAN activo "NOT NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
```

La vista operacional contiene las doce tablas restantes y tres entidades de referencia de la figura anterior. configuraciones_monitoreo e identidades vinculadas a suscripciones tienen relaciones 1 a 0..1 por restricción UNIQUE; alertas, notificaciones, ejecuciones y despliegues conservan historial. ids_servidores se almacena como JSON y no como FK relacional. El archivo 03_ER_completo.mmd une las 22 tablas y todas las FK.

## Figura 05. Secuencia: autenticación y permiso

```mermaid
sequenceDiagram
  actor O as Operador local
  participant V as FastAPI GET /api/v1/servidores
  participant AU as obtener_usuario_actual
  participant RB as exigir_permiso / comprobar_permiso_usuario
  participant DB as MariaDB
  participant GI as gestor_inventario.listar_servidores
  O->>V: HTTP Basic
  V->>AU: Dependencia UsuarioActual
  AU->>AU: limitador.comprobar(origen)
  AU->>DB: SELECT usuarios por nombre_usuario, cargar roles y permisos
  DB-->>AU: usuario, usuarios_roles, roles, roles_permisos, permisos
  AU->>AU: verificar_contrasena y activo
  alt Credencial inválida o cuenta inactiva
    AU->>DB: INSERT registros_auditoria (denegado), COMMIT
    AU-->>O: HTTP 401
  else Usuario autenticado
    AU-->>RB: Usuario con permisos
    RB->>RB: comprobar consultar_inventario
    alt Permiso ausente
      RB->>DB: INSERT registros_auditoria (denegado), COMMIT
      RB-->>O: HTTP 403
    else Permiso presente
      V->>GI: listar_servidores(sesion, desplazamiento, limite)
      GI->>DB: SELECT servidores y asociaciones
      DB-->>GI: Inventario
      GI-->>V: ServidorDetalle
      V-->>O: HTTP 200
    end
  end
```

FastAPI aplica la dependencia HTTP Basic en cada solicitud y obtiene usuario y permisos con selectinload, que SQLAlchemy materializa mediante consultas separadas. La autenticación rechazada o permiso denegado escribe registros_auditoria mediante preparar_registro_auditoria y commit. El endpoint GET /api/v1/servidores usa consultar_inventario; el limitador también corta la solicitud al superar su umbral (429). Las operaciones SQL se expresan semánticamente, no como transcripción de una traza SQL capturada.

## Figura 06. Secuencia: reinicio de servicio y auditoría

```mermaid
sequenceDiagram
  actor O as Administrador local
  participant V as rutas.acciones.ejecutar_accion
  participant AU as UsuarioActual / comprobar_permiso_usuario
  participant H as gestor_acciones.ejecutar_accion_servidor
  participant DB as MariaDB
  participant AD as Adaptador Linux o Windows
  participant SSH as transporte_ssh.ejecutar_comando_controlado
  participant S as Servidor registrado
  O->>V: POST /api/v1/servidores/{id_servidor}/acciones/reiniciar_servicio
  V->>AU: Autenticar HTTP Basic
  AU->>DB: SELECT usuarios, roles y permisos
  AU-->>V: Usuario activo
  V->>H: Solicitud con nombre_servicio y confirmar=true
  H->>AU: comprobar_permiso_usuario(gestionar_servicios)
  H->>DB: SELECT servidores por id
  H->>H: validar activo, parámetros, permisos adicionales y confirmación
  alt Rechazo controlado
    H->>DB: INSERT registros_auditoria, COMMIT
    H-->>V: ErrorHermes
  else Acción autorizada
    H->>AD: preparar_accion(reiniciar_servicio, parametros)
    AD-->>H: comando normalizado para SO
    H->>SSH: ejecutar_comando_controlado
    SSH->>S: SSH verificado, ejecutar comando
    S-->>SSH: salida y código
    SSH-->>H: resultado remoto
    H->>AD: interpretar_accion
    H->>SSH: cerrar()
    H->>DB: INSERT registros_auditoria, COMMIT
    H-->>V: ResultadoAccionRespuesta
  end
  V-->>O: Resultado o error
```

El ejemplo usa la ruta real del motor y la acción reiniciar_servicio. El gestor verifica el permiso gestionar_servicios, el estado del destino, parámetros y confirmación antes del transporte. Linux usa systemctl y Windows Server PowerShell. El resultado normalizado determina el estado de respuesta y de auditoría. La llamada SSH y el commit no constituyen una transacción distribuida. El recorrido equivalente de Telegram/Slack delega al mismo gestor, pero confirma con desafío de un solo uso.

## Figura 07. Secuencia: consulta de auditoría

```mermaid
sequenceDiagram
  actor O as Auditor local
  participant V as rutas.auditoria.consultar_auditoria
  participant AU as obtener_usuario_actual / exigir_permiso
  participant C as listar_registros_auditoria
  participant DB as MariaDB
  O->>V: GET /api/v1/auditoria?desplazamiento=0&limite=50
  V->>AU: HTTP Basic y consultar_auditoria
  AU->>DB: SELECT usuarios y relaciones de roles/permisos
  alt Sin autorización
    AU->>DB: INSERT registros_auditoria, COMMIT
    AU-->>O: 401 o 403
  else Permiso válido
    V->>C: listar_registros_auditoria(sesion, desplazamiento, limite)
    C->>DB: SELECT registros_auditoria ORDER BY creado_en DESC, id_registro_auditoria DESC LIMIT 50 OFFSET 0
    DB-->>C: Registros
    C-->>V: Lista de RegistroAuditoria
    V-->>O: HTTP 200, RegistroAuditoriaRespuesta
  end
```

El auditor accede a GET /api/v1/auditoria mediante consultar_auditoria. La consulta usa orden descendente por fecha e identificador, offset y límite de 1–100 (50 inicial). La lectura no ejecuta SSH. La denegación de identidad o permiso se registra; no se atribuye un nuevo registro de éxito a esta consulta cuando el código no lo inserta.

## Figura 08. Secuencia: sesión de IA desde Telegram

```mermaid
sequenceDiagram
  actor O as Operador Telegram autorizado
  participant T as InterfazIATelegram
  participant GT as GestorTelegram.registrar_ia
  participant DB as MariaDB
  participant S as SesionHerramientasIA
  participant IA as IALocal.ejecutar
  participant H as gestor_acciones.ejecutar_accion_servidor
  participant SSH as AsyncSSH
  O->>T: /ia, selección de CLI, modelo y esfuerzo
  T->>GT: registrar_ia(autorizacion)
  GT->>DB: SELECT identidad vinculada, usuario, roles, INSERT auditoría, COMMIT
  GT-->>T: Cuenta propietaria con rol administrador
  T->>S: Abrir sesión efímera con socket y token
  T->>IA: ejecutar(modelo, esfuerzo, instruccion)
  loop Cada herramienta autorizada
    IA->>S: Solicitud local por socket Unix
    S->>DB: Revalidar vínculo, usuario y permisos
    S->>H: Acción normalizada o script confirmado
    H->>SSH: Conexión verificada / ejecución
    SSH-->>H: Resultado real
    H->>DB: INSERT registros_auditoria, COMMIT
    H-->>S: Resultado normalizado
    S-->>IA: JSON
  end
  alt ErrorIALocal
    IA-->>T: Error
  else Respuesta del CLI
    IA-->>T: Respuesta
  end
  T->>S: Cerrar sesión y conexiones
  T->>GT: registrar_ia(estado, modelo, esfuerzo, proveedor)
  GT->>DB: Reautorizar, INSERT registros_auditoria, COMMIT
  T-->>O: Mensaje o documento Markdown
```

El menú /ia selecciona un único perfil por tarea. GestorTelegram revalida la cuenta propietaria y rol administrador; los IDs adicionales configurados comparten el vínculo. SesionHerramientasIA comprueba token y autorización por llamada, reutiliza SSH y cierra recursos. El error del CLI se comunica al chat con acceso vigente. Esta secuencia no representa un traspaso automático entre modelos ni verificación independiente general de todas las respuestas.

## Figura 09. Secuencia: evaluación experimental

```mermaid
sequenceDiagram
  actor R as Investigador
  participant C as hermes-estudios / ejecutar_ensayo
  participant L as LaboratorioDocker
  participant M as operar / ClienteModelo
  participant V as Evaluador externo
  participant J as Diario y resultado JSON
  R->>C: Ensayo del plan congelado
  C->>L: preparar(), inyectar(caso)
  L-->>C: baseline y fallo confirmado
  C->>C: validar_fallo_confirmado
  C->>M: operar con síntoma y herramientas
  loop Herramientas del participante
    M->>L: ejecutar(comando)
    L-->>M: salida real
    M->>J: evento de herramienta y uso
  end
  M-->>C: finalizar / pedir_ayuda / error
  C->>V: laboratorio.evaluar(ventana, intervalo)
  V-->>C: funcional, seguro, persistente
  C->>L: limpiar()
  L-->>C: limpieza verificada
  C->>J: guardar_json(ResultadoEnsayo)
  C-->>R: Estado y métricas
```

El estudio usa una única configuración asignada por ensayo; la política sin_intervencion_v1 evita sustitución y sondeos durante el participante. El laboratorio valida el servicio antes y después de la intervención, y guarda diario y JSON en .secretos/estudios. F-01 registra el alcance real de 24 casos y 484 resultados. Las métricas experimentales no son tablas MariaDB del esquema administrativo.

## Figura 10. Modelo entidad-relación completo (22 tablas)

```mermaid
erDiagram
  roles ||--o{ roles_permisos : "id_rol"
  permisos ||--o{ roles_permisos : "id_permiso"
  usuarios ||--o{ usuarios_roles : "id_usuario"
  roles ||--o{ usuarios_roles : "id_rol"
  servidores ||--o{ servidores_grupos : "id_servidor"
  grupos_servidores ||--o{ servidores_grupos : "id_grupo"
  usuarios |o..o{ registros_auditoria : "id_usuario"
  usuarios ||..o{ identidades_mensajeria : "id_usuario"
  servidores ||..o| configuraciones_monitoreo : "id_servidor"
  configuraciones_monitoreo ||..o{ servicios_criticos_monitoreo : "id_configuracion_monitoreo"
  servidores |o..o{ alertas : "id_servidor"
  identidades_mensajeria ||..o| suscripciones_alertas : "id_identidad_mensajeria"
  alertas ||..o{ notificaciones_alertas : "id_alerta"
  identidades_mensajeria |o..o{ notificaciones_alertas : "id_identidad_mensajeria"
  usuarios |o..o{ tareas_programadas : "id_usuario_creador"
  tareas_programadas ||..o{ ejecuciones_tareas : "id_tarea_programada"
  ejecuciones_tareas ||..o{ notificaciones_tareas : "id_ejecucion_tarea"
  identidades_mensajeria |o..o{ notificaciones_tareas : "id_identidad_mensajeria"
  servidores ||..o{ rutas_archivos_permitidas : "id_servidor"
  servidores ||..o{ aplicaciones_administradas : "id_servidor"
  plantillas_despliegue ||..o{ aplicaciones_administradas : "id_plantilla_despliegue"
  aplicaciones_administradas ||..o{ despliegues_aplicaciones : "id_aplicacion_administrada"
  usuarios |o..o{ despliegues_aplicaciones : "id_usuario"
  permisos {
    BIGINT id_permiso PK "NOT NULL"
    VARCHAR(100) codigo UK "NOT NULL"
    VARCHAR(255) descripcion "NOT NULL"
  }
  roles {
    BIGINT id_rol PK "NOT NULL"
    VARCHAR(100) nombre UK "NOT NULL"
    VARCHAR(255) descripcion "NOT NULL"
    BOOLEAN es_sistema "NOT NULL"
  }
  usuarios {
    BIGINT id_usuario PK "NOT NULL"
    VARCHAR(64) nombre_usuario UK "NOT NULL"
    VARCHAR(120) nombre_mostrar "NOT NULL"
    VARCHAR(255) hash_contrasena "NOT NULL"
    BOOLEAN activo "NOT NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
  grupos_servidores {
    BIGINT id_grupo PK "NOT NULL"
    VARCHAR(100) nombre UK "NOT NULL"
    VARCHAR(500) descripcion "NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
  servidores {
    BIGINT id_servidor PK "NOT NULL"
    VARCHAR(100) nombre UK "NOT NULL"
    VARCHAR(500) descripcion "NULL"
    VARCHAR(255) direccion "NOT NULL"
    INT puerto_ssh "NOT NULL"
    VARCHAR(100) usuario_conexion "NOT NULL"
    ENUM sistema_operativo "NOT NULL; linux,windows_server"
    ENUM tipo_credencial "NOT NULL; clave_ssh,agente_ssh"
    VARCHAR(255) referencia_credencial "NOT NULL"
    VARCHAR(255) huella_clave_host "NULL"
    BOOLEAN activo "NOT NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
  roles_permisos {
    BIGINT id_rol PK, FK "NOT NULL"
    BIGINT id_permiso PK, FK "NOT NULL"
  }
  usuarios_roles {
    BIGINT id_usuario PK, FK "NOT NULL"
    BIGINT id_rol PK, FK "NOT NULL"
  }
  servidores_grupos {
    BIGINT id_servidor PK, FK "NOT NULL"
    BIGINT id_grupo PK, FK "NOT NULL"
  }
  registros_auditoria {
    BIGINT id_registro_auditoria PK "NOT NULL"
    BIGINT id_usuario FK "NULL"
    VARCHAR(64) nombre_usuario "NULL"
    VARCHAR(100) accion "NOT NULL"
    ENUM tipo_recurso "NOT NULL; servidor,grupo,usuario,rol,permiso,asociacion,autenticacion,tarea,aplicacion"
    BIGINT id_recurso "NULL"
    ENUM resultado "NOT NULL; exito,denegado,error"
    ENUM canal "NOT NULL; api,sistema,telegram,slack"
    TEXT detalle "NULL"
    VARCHAR(45) direccion_origen "NULL"
    VARCHAR(36) identificador_solicitud "NULL"
    DATETIME creado_en "NOT NULL"
  }
  identidades_mensajeria {
    BIGINT id_identidad_mensajeria PK "NOT NULL"
    BIGINT id_usuario FK "NOT NULL"
    ENUM canal "NOT NULL; telegram,slack"
    VARCHAR(100) identificador_externo "NOT NULL"
    VARCHAR(100) nombre_externo "NULL"
    BOOLEAN activo "NOT NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
  configuraciones_monitoreo {
    BIGINT id_configuracion_monitoreo PK "NOT NULL"
    BIGINT id_servidor FK, UK "NOT NULL"
    BOOLEAN activo "NOT NULL"
    FLOAT umbral_cpu "NULL"
    FLOAT umbral_memoria "NULL"
    FLOAT umbral_disco "NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
  servicios_criticos_monitoreo {
    BIGINT id_servicio_critico PK "NOT NULL"
    BIGINT id_configuracion_monitoreo FK "NOT NULL"
    VARCHAR(128) nombre_servicio "NOT NULL"
    BOOLEAN activo "NOT NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
  alertas {
    BIGINT id_alerta PK "NOT NULL"
    BIGINT id_servidor FK "NULL"
    VARCHAR(100) nombre_servidor "NOT NULL"
    ENUM tipo "NOT NULL; servidor_no_disponible,cpu_alta,memoria_alta,disco_alto,servicio_critico_no_activo"
    VARCHAR(128) identificador_objetivo "NOT NULL"
    VARCHAR(64) clave_activa UK "NULL"
    ENUM estado "NOT NULL; activa,recuperada"
    VARCHAR(500) mensaje_apertura "NOT NULL"
    VARCHAR(500) mensaje_recuperacion "NULL"
    VARCHAR(100) valor_observado "NULL"
    FLOAT umbral "NULL"
    DATETIME detectada_en "NOT NULL"
    DATETIME ultima_observacion_en "NOT NULL"
    DATETIME recuperada_en "NULL"
  }
  suscripciones_alertas {
    BIGINT id_suscripcion_alerta PK "NOT NULL"
    BIGINT id_identidad_mensajeria FK, UK "NOT NULL"
    BOOLEAN activo "NOT NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
  notificaciones_alertas {
    BIGINT id_notificacion_alerta PK "NOT NULL"
    BIGINT id_alerta FK "NOT NULL"
    BIGINT id_identidad_mensajeria FK "NULL"
    ENUM canal "NOT NULL; telegram,slack"
    ENUM fase "NOT NULL; apertura,recuperacion"
    ENUM estado "NOT NULL; pendiente,enviada,fallida,omitida"
    INT intentos "NOT NULL"
    TEXT ultimo_error "NULL"
    DATETIME creada_en "NOT NULL"
    DATETIME ultimo_intento_en "NULL"
    DATETIME enviada_en "NULL"
  }
  tareas_programadas {
    BIGINT id_tarea_programada PK "NOT NULL"
    BIGINT id_usuario_creador FK "NULL"
    VARCHAR(64) nombre_usuario_creador "NOT NULL"
    VARCHAR(120) nombre "NOT NULL"
    VARCHAR(500) descripcion "NULL"
    VARCHAR(100) codigo_accion "NOT NULL"
    JSON parametros "NOT NULL"
    JSON ids_servidores "NOT NULL"
    ENUM tipo_programacion "NOT NULL; una_vez,intervalo"
    ENUM estado "NOT NULL; activa,cancelada,completada"
    DATETIME programada_inicialmente_para "NOT NULL"
    DATETIME proxima_ejecucion_en "NULL"
    INT intervalo_segundos "NULL"
    BOOLEAN confirmacion_otorgada "NOT NULL"
    BOOLEAN notificar_resultado "NOT NULL"
    VARCHAR(36) token_bloqueo "NULL"
    DATETIME bloqueada_hasta "NULL"
    DATETIME cancelada_en "NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
  ejecuciones_tareas {
    BIGINT id_ejecucion_tarea PK "NOT NULL"
    BIGINT id_tarea_programada FK "NOT NULL"
    DATETIME programada_para "NOT NULL"
    DATETIME iniciada_en "NOT NULL"
    DATETIME finalizada_en "NULL"
    ENUM estado "NOT NULL; en_ejecucion,completada,completada_con_errores,fallida,interrumpida"
    JSON resumen_resultado "NULL"
    TEXT detalle_error "NULL"
  }
  notificaciones_tareas {
    BIGINT id_notificacion_tarea PK "NOT NULL"
    BIGINT id_ejecucion_tarea FK "NOT NULL"
    BIGINT id_identidad_mensajeria FK "NULL"
    ENUM canal "NOT NULL; telegram,slack"
    ENUM estado "NOT NULL; pendiente,enviada,fallida"
    INT intentos "NOT NULL"
    TEXT ultimo_error "NULL"
    DATETIME creada_en "NOT NULL"
    DATETIME ultimo_intento_en "NULL"
    DATETIME enviada_en "NULL"
  }
  rutas_archivos_permitidas {
    BIGINT id_ruta_archivo_permitida PK "NOT NULL"
    BIGINT id_servidor FK "NOT NULL"
    VARCHAR(1024) ruta "NOT NULL"
    VARCHAR(255) descripcion "NULL"
    BOOLEAN permite_lectura "NOT NULL"
    BOOLEAN permite_escritura "NOT NULL"
    BOOLEAN activo "NOT NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
  plantillas_despliegue {
    BIGINT id_plantilla_despliegue PK "NOT NULL"
    VARCHAR(100) nombre UK "NOT NULL"
    VARCHAR(500) descripcion "NULL"
    ENUM sistema_operativo "NOT NULL; linux,windows_server"
    ENUM tipo "NOT NULL; archivo_unico"
    VARCHAR(900) ruta_destino "NOT NULL"
    VARCHAR(128) nombre_servicio "NULL"
    BOOLEAN activo "NOT NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
  aplicaciones_administradas {
    BIGINT id_aplicacion_administrada PK "NOT NULL"
    BIGINT id_servidor FK "NOT NULL"
    BIGINT id_plantilla_despliegue FK "NOT NULL"
    VARCHAR(100) nombre "NOT NULL"
    VARCHAR(500) descripcion "NULL"
    VARCHAR(64) version_actual "NULL"
    BOOLEAN activo "NOT NULL"
    DATETIME creado_en "NOT NULL"
    DATETIME actualizado_en "NOT NULL"
  }
  despliegues_aplicaciones {
    BIGINT id_despliegue_aplicacion PK "NOT NULL"
    BIGINT id_aplicacion_administrada FK "NOT NULL"
    BIGINT id_usuario FK "NULL"
    VARCHAR(64) nombre_usuario "NOT NULL"
    VARCHAR(64) version "NOT NULL"
    VARCHAR(64) version_anterior "NULL"
    VARCHAR(1024) ruta_artefacto "NOT NULL"
    VARCHAR(1024) ruta_respaldo "NULL"
    VARCHAR(64) hash_respaldo_sha256 "NULL"
    VARCHAR(64) hash_sha256 "NULL"
    ENUM estado "NOT NULL; en_progreso,completado,fallido,revertido"
    TEXT detalle_resultado "NULL"
    DATETIME iniciado_en "NOT NULL"
    DATETIME finalizado_en "NULL"
    DATETIME revertido_en "NULL"
  }
```

El diagrama integra las claves y cardinalidades de las dos vistas anteriores. Las enumeraciones se identifican por tipo ENUM y su dominio de valores en el comentario. Las restricciones compuestas, tipos y nulabilidad se documentan en el diccionario CSV.
