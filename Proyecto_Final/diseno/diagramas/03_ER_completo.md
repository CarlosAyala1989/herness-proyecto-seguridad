# Figura 10. Modelo entidad-relación completo (22 tablas)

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

Integra las 22 tablas de dominio y sus claves foráneas declaradas por las migraciones. Los campos JSON no representan relaciones físicas.
