# Figura 05. Secuencia: autenticación y permiso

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
