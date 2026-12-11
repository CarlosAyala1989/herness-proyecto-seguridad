# Figura 07. Secuencia: consulta de auditoría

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
