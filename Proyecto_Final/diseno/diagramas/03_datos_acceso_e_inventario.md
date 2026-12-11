# Figura 03. Datos: acceso e inventario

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
